
import os
import math
import time
import hashlib
import json

from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from threading import Lock

from backend.services.national.location_service import (
    district_location_service
)

from backend.services.national.national_weather_service import (
    national_weather_service
)

from backend.services.national.national_cache import (
    national_cache
)

from backend.services.national.api_budget import (
    national_api_budget
)

from backend.services.national.weather_screening_service import (
    weather_screening_service
)


class DistrictWeatherService:

    def __init__(
        self,
        location_service=None,
        weather_service=None,
        cache=None,
        budget=None
    ):

        self.location_service = (
            location_service or district_location_service
        )

        self.weather_service = (
            weather_service or national_weather_service
        )

        self.cache = cache or national_cache

        self.budget = budget or national_api_budget

        self.lock = Lock()

        self.batch_size = int(
            os.getenv(
                "NATIONAL_WEATHER_BATCH_SIZE",
                "10"
            )
        )

        self.refresh_hours = float(
            os.getenv(
                "NATIONAL_WEATHER_REFRESH_HOURS",
                "12"
            )
        )

        if not 1 <= self.batch_size <= 10:

            raise ValueError(
                "Batch size must be between 1 and 10."
            )

        if (
            not math.isfinite(self.refresh_hours)
            or self.refresh_hours < 6
        ):

            raise ValueError(
                "Refresh interval must be at least 6 hours."
            )

    @staticmethod
    def today():

        return datetime.now(
            ZoneInfo("Asia/Kolkata")
        ).date().isoformat()

    @staticmethod
    def now():

        return datetime.now(
            timezone.utc
        ).isoformat()

    def get_cache_key(
        self,
        location,
        forecast_days
    ):

        identity = {

            "location_id": location["location_id"],

            "latitude": location["latitude"],

            "longitude": location["longitude"],

            "forecast_days": forecast_days,

            "timezone": "Asia/Kolkata"

        }

        fingerprint = hashlib.sha256(

            json.dumps(
                identity,
                sort_keys=True
            ).encode("utf-8")

        ).hexdigest()[:20]

        return (
            f"district_weather_v1:{fingerprint}"
        )

    def valid_forecast(
        self,
        weather,
        forecast_days
    ):

        daily = weather.get(
            "daily_forecast", []
        )

        if len(daily) != forecast_days:

            return False

        if not daily:

            return False

        return (
            daily[0].get("date")
            == self.today()
        )

    def get_cached_weather(
        self,
        location,
        forecast_days
    ):

        key = self.get_cache_key(
            location,
            forecast_days
        )

        cached = self.cache.get(key)

        if cached is None:

            return None

        if not self.valid_forecast(
            cached["data"],
            forecast_days
        ):

            return None

        weather = dict(cached["data"])

        weather["retrieval_status"] = "cached"

        weather["cache_age_hours"] = (
            cached["age_hours"]
        )

        return weather

    def get_stale_weather(
        self,
        location,
        forecast_days
    ):

        key = self.get_cache_key(
            location,
            forecast_days
        )

        cached = self.cache.get(
            key,
            allow_stale=True
        )

        if cached is None:

            return None

        return {

            "location_id":
                location["location_id"],

            "location_name":
                location["location_name"],

            "state":
                location["state"],

            "cache_age_hours":
                cached["age_hours"],

            "cached_at":
                cached["cached_at"],

            "weather":
                cached["data"],

            "usable_for_current_screening":
                False,

            "warning": (
                "Previous forecast only. "
                "Not used for current disaster screening."
            )

        }

    def get_district_weather(
        self,
        forecast_days=7,
        limit=None,
        state=None,
        allow_live_fetch=False
    ):

        if (
            type(forecast_days) is not int
            or not 1 <= forecast_days <= 7
        ):

            raise ValueError(
                "Forecast days must be between 1 and 7."
            )

        if limit is not None:

            if (
                type(limit) is not int
                or limit <= 0
            ):

                raise ValueError(
                    "Limit must be a positive integer."
                )

        with self.lock:

            return self.retrieve_weather(
                forecast_days,
                limit,
                state,
                allow_live_fetch
            )

    def retrieve_weather(
        self,
        forecast_days,
        limit,
        state,
        allow_live_fetch
    ):

        start_time = time.monotonic()

        started_at = self.now()

        if state:

            locations = (
                self.location_service
                .get_locations_by_state(state)
            )

        else:

            locations = (
                self.location_service
                .get_all_locations()
            )

        if not locations:

            raise ValueError(
                "No matching monitoring locations."
            )

        if limit is not None:

            locations = locations[:limit]

        results = []

        pending = []

        errors = []

        stale_locations = []

        cache_hits = 0

        live_locations = 0

        attempted_locations = 0

        batch_requests = 0

        successful_batches = 0

        def record_failure(location, reason):

            errors.append({

                "location_id":
                    location["location_id"],

                "location_name":
                    location["location_name"],

                "state":
                    location["state"],

                "error": str(reason)

            })

            stale = self.get_stale_weather(
                location,
                forecast_days
            )

            if stale is not None:

                stale_locations.append(stale)

        # STEP 1: Check existing forecasts.

        for location in locations:

            cached = self.get_cached_weather(
                location,
                forecast_days
            )

            if cached is not None:

                results.append(cached)

                cache_hits += 1

            else:

                pending.append(location)

        # STEP 2: Retrieve missing forecasts.

        for index in range(
            0,
            len(pending),
            self.batch_size
        ):

            batch = pending[
                index:index + self.batch_size
            ]

            if not allow_live_fetch:

                for location in batch:

                    record_failure(
                        location,
                        "Live retrieval is disabled."
                    )

                continue

            reservation = self.budget.reserve_request(
                len(batch)
            )

            if not reservation["allowed"]:

                for location in batch:

                    record_failure(
                        location,
                        "Daily location budget exceeded."
                    )

                continue

            attempted_locations += len(batch)

            batch_requests += 1

            try:

                response = (
                    self.weather_service
                    .fetch_weather_batch(
                        batch,
                        forecast_days
                    )
                )

                if len(response) != len(batch):

                    raise ValueError(
                        "Weather response count mismatch."
                    )

                successful_batches += 1

            except Exception as error:

                for location in batch:

                    record_failure(location, error)

                # Stop further requests during
                # a provider failure.

                remaining = pending[
                    index + self.batch_size:
                ]

                for location in remaining:

                    record_failure(
                        location,
                        "Retrieval stopped after provider failure."
                    )

                break

            for location, raw_weather in zip(
                batch,
                response
            ):

                try:

                    weather = (
                        self.weather_service
                        .process_location_weather(
                            location,
                            raw_weather,
                            forecast_days
                        )
                    )

                    if not self.valid_forecast(
                        weather,
                        forecast_days
                    ):

                        raise ValueError(
                            "Forecast date or length mismatch."
                        )

                    weather["weather_fetched_at"] = (
                        self.now()
                    )

                    self.cache.set(

                        self.get_cache_key(
                            location,
                            forecast_days
                        ),

                        weather,

                        ttl_hours=self.refresh_hours

                    )

                    weather["retrieval_status"] = (
                        "live"
                    )

                    weather["cache_age_hours"] = 0

                    results.append(weather)

                    live_locations += 1

                except Exception as error:

                    record_failure(location, error)

            # Avoid rapid consecutive requests.

            if index + self.batch_size < len(pending):

                time.sleep(2)

        # STEP 3: Prepare national weather summary.

        summary = (
            self.weather_service
            .create_national_summary(
                results,
                len(locations)
            )
        )

        summary.update({

            "locations_requested": len(locations),

            "locations_analyzed": len(results),

            "locations_failed":
                len(locations) - len(results),

            "cache_hits": cache_hits,

            "live_locations": live_locations,

            "attempted_locations": attempted_locations,

            "stale_locations": len(stale_locations),

            "coverage_percentage": round(

                len(results)
                / len(locations)
                * 100,

                2

            )

        })

        if not results:

            status = "failed"

        elif len(results) < len(locations):

            status = "partial"

        else:

            status = "success"

        return {

            "status": status,

            "country": "India",

            "monitoring_mode": "district",

            "state_filter": state,

            "forecast_days": forecast_days,

            "started_at": started_at,

            "generated_at": self.now(),

            "fetched_at": max(

                (
                    item["weather_fetched_at"]

                    for item in results

                    if item.get("weather_fetched_at")
                ),

                default=None

            ),

            "execution_time_seconds": round(

                time.monotonic() - start_time,

                2

            ),

            "batch_requests": batch_requests,

            "successful_batches": successful_batches,

            "summary": summary,

            "locations": results,

            "stale_locations": stale_locations,

            "errors": errors,

            "api_budget": self.budget.get_usage(),

            "cache_status": self.cache.get_status(),

            "source": "Open-Meteo Weather Forecast API",

            "nationwide_complete_coverage": False,

            "disclaimer": (

                "District representative point forecasts "
                "may not reflect conditions throughout "
                "each district. Expired forecasts are "
                "excluded from current screening. "
                "Weather forecasts do not confirm disasters."

            )

        }

    def assess_district_weather(
        self,
        forecast_days=7,
        limit=None,
        state=None,
        allow_live_fetch=False
    ):

        weather = self.get_district_weather(

            forecast_days=forecast_days,

            limit=limit,

            state=state,

            allow_live_fetch=allow_live_fetch

        )

        screening = (
            weather_screening_service
            .screen_national_weather(weather)
        )

        return {

            "status": screening["status"],

            "country": "India",

            "generated_at": self.now(),

            "weather": weather,

            "screening": screening,

            "experimental": True

        }


district_weather_service = DistrictWeatherService()
