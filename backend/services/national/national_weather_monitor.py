
import os
import math
import time
import json

from datetime import date, timedelta
from threading import Lock

from backend.services.national.district_weather_service import (
    DistrictWeatherService
)
from backend.services.national.api_retry import (
    national_api_retry
)

from backend.services.national.weather_screening_service import (
    weather_screening_service
)



class PacedDistrictWeatherService(DistrictWeatherService):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)

        self.minimum_batch_interval = float(
            os.getenv(
                "NATIONAL_WEATHER_BATCH_INTERVAL_SECONDS",
                "5"
            )
        )

        if (
            not math.isfinite(self.minimum_batch_interval)
            or self.minimum_batch_interval < 5
        ):
            raise ValueError(
                "Batch interval must be at least 5 seconds."
            )

        self.progress_enabled = (
            os.getenv(
                "NATIONAL_WEATHER_PROGRESS_ENABLED",
                "true"
            ).lower() == "true"
        )

        self.last_request_time = None

        self.request_lock = Lock()

        self.original_weather_service = self.weather_service

        self.weather_service = self

        self.retry_service = national_api_retry

        self.batch_number = 0

        self.http_attempts = 0

        self.retry_attempts = 0

        self.successful_locations = 0

    def log_progress(self, message):

        if self.progress_enabled:

            print(
                f"[NATIONAL WEATHER] {message}",
                flush=True
            )

    def reset_progress(self):

        self.batch_number = 0

        self.http_attempts = 0

        self.retry_attempts = 0

        self.successful_locations = 0

    def get_district_weather(self, *args, **kwargs):

        with self.lock:

            self.reset_progress()

            # Bind the original method's arguments
            # without acquiring the same lock twice.

            import inspect

            signature = inspect.signature(
                super().get_district_weather
            )

            arguments = signature.bind(*args, **kwargs)

            arguments.apply_defaults()

            forecast_days = arguments.arguments[
                "forecast_days"
            ]

            limit = arguments.arguments["limit"]

            state = arguments.arguments["state"]

            allow_live_fetch = arguments.arguments[
                "allow_live_fetch"
            ]

            if (
                type(forecast_days) is not int
                or not 1 <= forecast_days <= 7
            ):
                raise ValueError(
                    "Forecast days must be between 1 and 7."
                )

            if limit is not None and (
                type(limit) is not int or limit <= 0
            ):
                raise ValueError(
                    "Limit must be a positive integer."
                )

            self.log_progress(
                "Starting district weather retrieval."
            )

            result = self.retrieve_weather(
                forecast_days,
                limit,
                state,
                allow_live_fetch
            )

            result["request_statistics"] = {

                "logical_batches": self.batch_number,

                "http_attempts": self.http_attempts,

                "retry_attempts": self.retry_attempts,

                "locations_with_validated_responses":
                    self.successful_locations

            }

            summary = result["summary"]

            self.log_progress(
                f"Completed: "
                f"{summary['locations_analyzed']}/"
                f"{summary['locations_requested']} locations."
            )

            self.log_progress(
                f"Cache hits: {summary['cache_hits']} | "
                f"Live locations: {summary['live_locations']} | "
                f"HTTP attempts: {self.http_attempts} | "
                f"Retries: {self.retry_attempts}"
            )

            return result

    def fetch_weather_batch(
        self,
        locations,
        forecast_days=7
    ):

        self.batch_number += 1

        batch_number = self.batch_number

        self.log_progress(
            f"Batch {batch_number}: "
            f"requesting {len(locations)} locations."
        )

        def operation():

            with self.request_lock:

                if self.last_request_time is not None:

                    elapsed = (
                        time.monotonic()
                        - self.last_request_time
                    )

                    remaining = (
                        self.minimum_batch_interval
                        - elapsed
                    )

                    if remaining > 0:

                        time.sleep(remaining)

                self.last_request_time = time.monotonic()

                self.http_attempts += 1

                response = (
                    self.original_weather_service
                    .fetch_weather_batch(
                        locations,
                        forecast_days
                    )
                )

                self.validate_batch_response(
                    locations,
                    response
                )

                return response

        def reserve_retry():

            reservation = self.budget.reserve_request(
                len(locations)
            )

            if reservation["allowed"]:

                self.retry_attempts += 1

            return reservation

        response = self.retry_service.execute(

            operation=operation,

            reserve_retry=reserve_retry,

            progress=self.log_progress

        )

        self.successful_locations += len(locations)

        self.log_progress(
            f"Batch {batch_number} completed | "
            f"Validated live responses: "
            f"{self.successful_locations} | "
            f"HTTP attempts: {self.http_attempts}"
        )

        return response

    def validate_batch_response(
        self,
        locations,
        response
    ):

        if len(response) != len(locations):

            raise ValueError(
                "Weather response count mismatch."
            )

        for location, weather in zip(
            locations,
            response
        ):

            latitude = float(weather["latitude"])

            longitude = float(weather["longitude"])

            if not (

                math.isfinite(latitude)

                and math.isfinite(longitude)

                and -90 <= latitude <= 90

                and -180 <= longitude <= 180

            ):

                raise ValueError(
                    "Invalid weather grid coordinates."
                )

            distance = self.distance_km(

                location["latitude"],

                location["longitude"],

                latitude,

                longitude

            )

            if distance > 75:

                raise ValueError(
                    "Unexpected weather grid distance "
                    f"for {location['location_name']}: "
                    f"{distance:.2f} km"
                )

    @staticmethod
    def distance_km(lat1, lon1, lat2, lon2):

        radius = 6371.0

        lat1, lon1, lat2, lon2 = map(
            math.radians,
            [lat1, lon1, lat2, lon2]
        )

        dlat = lat2 - lat1

        dlon = lon2 - lon1

        a = (

            math.sin(dlat / 2) ** 2

            + math.cos(lat1)

            * math.cos(lat2)

            * math.sin(dlon / 2) ** 2

        )

        a = min(1.0, max(0.0, a))

        return (
            2 * radius
            * math.asin(math.sqrt(a))
        )

    def process_location_weather(
        self,
        location,
        weather,
        forecast_days
    ):

        return (
            self.original_weather_service
            .process_location_weather(
                location,
                weather,
                forecast_days
            )
        )

    def create_national_summary(
        self,
        results,
        total_locations
    ):

        return (
            self.original_weather_service
            .create_national_summary(
                results,
                total_locations
            )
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

        today = date.fromisoformat(
            self.today()
        )

        expected_dates = [

            (
                today + timedelta(days=index)
            ).isoformat()

            for index in range(forecast_days)

        ]

        actual_dates = [

            item.get("date")

            for item in daily

        ]

        return actual_dates == expected_dates



class NationalWeatherMonitor:

    def __init__(self, weather_service=None):

        self.weather_service = (

            weather_service

            or PacedDistrictWeatherService()

        )

        self.lock = Lock()

        self.max_flood_candidates = int(

            os.getenv(
                "NATIONAL_MAX_FLOOD_CANDIDATES",
                "20"
            )

        )

        self.max_landslide_candidates = int(

            os.getenv(
                "NATIONAL_MAX_LANDSLIDE_CANDIDATES",
                "20"
            )

        )

        if not 1 <= self.max_flood_candidates <= 100:

            raise ValueError(
                "Invalid flood candidate limit."
            )

        if not 1 <= self.max_landslide_candidates <= 100:

            raise ValueError(
                "Invalid landslide candidate limit."
            )

    def run_monitoring(
        self,
        forecast_days=7,
        allow_live_fetch=False
    ):

        if not self.lock.acquire(blocking=False):

            raise RuntimeError(
                "National monitoring is already running."
            )

        try:

            return self.run_cycle(

                forecast_days,

                allow_live_fetch

            )

        finally:

            self.lock.release()

    def run_cycle(
        self,
        forecast_days,
        allow_live_fetch
    ):

        start = time.monotonic()

        weather = (

            self.weather_service
            .get_district_weather(

                forecast_days=forecast_days,

                allow_live_fetch=allow_live_fetch

            )

        )

        screening = (

            weather_screening_service
            .screen_national_weather(weather)

        )

        candidates = screening["candidates"]

        flood_candidates = candidates["flood"]

        landslide_candidates = candidates["landslide"]

        wind_candidates = candidates["strong_wind"]

        selected_flood = flood_candidates[
            :self.max_flood_candidates
        ]

        selected_landslide = landslide_candidates[
            :self.max_landslide_candidates
        ]

        configured_locations = (

            self.weather_service.location_service
            .get_all_locations()

        )

        configured_states = {

            item["state"]

            for item in configured_locations

        }

        covered_states = {

            item["state"]

            for item in weather["locations"]

        }

        state_summary = self.create_state_summary(

            configured_locations,

            weather["locations"],

            screening

        )

        summary = {

            "configured_districts":
                len(configured_locations),

            "districts_with_weather":

                weather["summary"][
                    "locations_analyzed"
                ],

            "districts_screened":

                screening["summary"][
                    "locations_screened"
                ],

            "configured_states_and_territories":
                len(configured_states),

            "states_and_territories_with_weather":
                len(covered_states),

            "coverage_percentage":

                screening["summary"][
                    "coverage_percentage"
                ],

            "flood_screening_candidates":
                len(flood_candidates),

            "landslide_screening_candidates":
                len(landslide_candidates),

            "strong_wind_candidates":
                len(wind_candidates),

            "selected_flood_candidates":
                len(selected_flood),

            "selected_landslide_candidates":
                len(selected_landslide),

            "unselected_flood_candidates": (

                len(flood_candidates)

                - len(selected_flood)

            ),

            "unselected_landslide_candidates": (

                len(landslide_candidates)

                - len(selected_landslide)

            ),

            "live_locations":

                weather["summary"]["live_locations"],

            "cached_locations":

                weather["summary"]["cache_hits"],

            "external_batch_requests":

                weather["batch_requests"],

            "stale_locations":

                weather["summary"]["stale_locations"]

        }

        return {

            "status": screening["status"],

            "country": "India",

            "monitoring_mode": "district",

            "forecast_days": forecast_days,

            "generated_at": self.weather_service.now(),

            "weather_fetched_at":
                weather["fetched_at"],

            "execution_time_seconds": round(

                time.monotonic() - start,

                2

            ),

            "summary": summary,

            "state_summary": state_summary,

            "selected_candidates": {

                "flood": selected_flood,

                "landslide": selected_landslide,

                "strong_wind": wind_candidates

            },

            "weather": weather,

            "screening": screening,

            "api_budget": weather["api_budget"],

            "cache_status": weather["cache_status"],

            "ml_assessments_generated": False,

            "nationwide_complete_coverage": False,

            "experimental": True,

            "disclaimer": (

                "Weather screening is experimental. "
                "Candidates are not confirmed disasters. "
                "Unselected or unflagged locations are "
                "not necessarily safe. "
                "Earthquake and cyclone event monitoring "
                "require independent data sources."

            )

        }

    @staticmethod
    def create_state_summary(
        configured_locations,
        weather_locations,
        screening
    ):

        states = {}

        for location in configured_locations:

            state = location["state"]

            if state not in states:

                states[state] = {

                    "state": state,

                    "configured_districts": 0,

                    "districts_with_weather": 0,

                    "districts_screened": 0,

                    "flood_candidates": 0,

                    "landslide_candidates": 0,

                    "strong_wind_candidates": 0

                }

            states[state]["configured_districts"] += 1

        for location in weather_locations:

            states[location["state"]][
                "districts_with_weather"
            ] += 1

        for location in screening[
            "screened_locations"
        ]:

            states[location["state"]][
                "districts_screened"
            ] += 1

        for disaster, candidates in screening[
            "candidates"
        ].items():

            for candidate in candidates:

                state = candidate["state"]

                column = f"{disaster}_candidates"

                states[state][column] += 1

        for state in states.values():

            state["coverage_percentage"] = round(

                state["districts_screened"]

                / state["configured_districts"]

                * 100,

                2

            )

        return sorted(

            states.values(),

            key=lambda item: item["state"]

        )


national_weather_monitor = NationalWeatherMonitor()
