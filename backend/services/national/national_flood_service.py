
import os
import math
import time
import hashlib
import json

from datetime import datetime, timezone, date, timedelta
from zoneinfo import ZoneInfo
from threading import Lock

from backend.services.model_loader import model_loader

from backend.services.flood_forecast_service import (
    flood_forecast_service
)

from backend.services.national.national_cache import (
    national_cache
)

from backend.services.national.api_budget import (
    NationalAPIBudget
)

from backend.services.national.api_retry import (
    national_api_retry
)


class NationalFloodService:

    PROVIDER = "open_meteo_flood"

    SOURCE = "Open-Meteo Flood API (GloFAS)"

    def __init__(
        self,
        model_service=None,
        river_service=None,
        cache=None,
        budget=None,
        retry_service=None
    ):

        self.model_service = (
            model_service or model_loader
        )

        self.river_service = (
            river_service or flood_forecast_service
        )

        self.cache = cache or national_cache

        self.retry_service = (
            retry_service or national_api_retry
        )

        self.daily_limit = int(
            os.getenv(
                "NATIONAL_FLOOD_DAILY_LOCATION_LIMIT",
                "100"
            )
        )

        self.budget = budget or NationalAPIBudget(
            daily_limit=self.daily_limit
        )

        self.cache_hours = float(
            os.getenv(
                "NATIONAL_FLOOD_CACHE_HOURS",
                "12"
            )
        )

        self.request_interval = float(
            os.getenv(
                "NATIONAL_FLOOD_REQUEST_INTERVAL_SECONDS",
                "3"
            )
        )

        self.max_candidates = int(
            os.getenv(
                "NATIONAL_MAX_FLOOD_CANDIDATES",
                "20"
            )
        )

        if not 1 <= self.max_candidates <= 100:
            raise ValueError("Invalid candidate limit.")

        if (
            not math.isfinite(self.cache_hours)
            or self.cache_hours <= 0
        ):
            raise ValueError("Invalid cache duration.")

        if (
            not math.isfinite(self.request_interval)
            or self.request_interval < 3
        ):
            raise ValueError("Invalid request interval.")

        self.lock = Lock()

        self.last_request_time = None

    @staticmethod
    def now():

        return datetime.now(
            timezone.utc
        ).isoformat()

    @staticmethod
    def today():

        return datetime.now(
            ZoneInfo("Asia/Kolkata")
        ).date().isoformat()

    @staticmethod
    def valid_number(value):

        try:

            number = float(value)

            return (
                math.isfinite(number)
                and number >= 0
            )

        except (TypeError, ValueError):

            return False

    def get_cache_key(
        self,
        location,
        forecast_days
    ):

        identity = {

            "location_id": location["location_id"],

            "latitude": location["latitude"],

            "longitude": location["longitude"],

            "forecast_days": forecast_days

        }

        fingerprint = hashlib.sha256(

            json.dumps(
                identity,
                sort_keys=True
            ).encode("utf-8")

        ).hexdigest()[:20]

        return f"national_river_v1:{fingerprint}"

    def validate_river_forecast(self, river):

        dates = river.get("dates", [])

        discharge = river.get(
            "river_discharge", []
        )

        if not dates or len(dates) != len(discharge):

            raise ValueError(
                "Incomplete river discharge forecast."
            )

        parsed_dates = [

            date.fromisoformat(item)

            for item in dates

        ]

        if len(set(parsed_dates)) != len(parsed_dates):

            raise ValueError(
                "Duplicate river forecast dates."
            )

        if parsed_dates != sorted(parsed_dates):

            raise ValueError(
                "River forecast dates are not ordered."
            )

        for first, second in zip(
            parsed_dates,
            parsed_dates[1:]
        ):

            if second - first != timedelta(days=1):

                raise ValueError(
                    "Non-consecutive river forecast dates."
                )

        units = river.get(
            "units", {}
        ).get("river_discharge")

        if units not in (
            "m³/s",
            "m3/s",
            "m^3/s"
        ):

            raise ValueError(
                f"Unexpected river discharge units: {units}"
            )

        if not any(
            self.valid_number(value)
            for value in discharge
        ):

            raise ValueError(
                "No valid river discharge values."
            )

        return True

    def get_river_data(
        self,
        location,
        forecast_days,
        allow_live_fetch=False
    ):

        cache_key = self.get_cache_key(
            location,
            forecast_days
        )

        cached = self.cache.get(cache_key)

        if cached is not None:

            river = cached["data"]

            self.validate_river_forecast(river)

            if self.today() in river["dates"]:

                return river, "cached"

        if not allow_live_fetch:

            raise RuntimeError(
                "River forecast unavailable in fresh cache."
            )

        reservation = self.budget.reserve_request(

            1,

            provider=self.PROVIDER

        )

        if not reservation["allowed"]:

            raise RuntimeError(
                "National flood API budget exceeded."
            )

        def operation():

            if self.last_request_time is not None:

                elapsed = (

                    time.monotonic()
                    - self.last_request_time

                )

                remaining = (

                    self.request_interval
                    - elapsed

                )

                if remaining > 0:

                    time.sleep(remaining)

            self.last_request_time = time.monotonic()

            river = (
                self.river_service.get_river_forecast(

                    location["latitude"],

                    location["longitude"],

                    forecast_days

                )
            )

            self.validate_river_forecast(river)

            return river

        def reserve_retry():

            return self.budget.reserve_request(

                1,

                provider=self.PROVIDER

            )

        river = self.retry_service.execute(

            operation=operation,

            reserve_retry=reserve_retry

        )

        river["fetched_at"] = self.now()

        self.cache.set(

            cache_key,

            river,

            ttl_hours=self.cache_hours

        )

        return river, "live"

    def predict_location(
        self,
        location,
        candidate,
        river,
        retrieval_status
    ):

        self.validate_river_forecast(river)

        river_by_date = dict(

            zip(
                river["dates"],
                river["river_discharge"]
            )

        )

        daily_predictions = []

        skipped_dates = []

        for weather in location["daily_forecast"]:

            forecast_date = weather["date"]

            precipitation = weather.get(
                "precipitation_mm"
            )

            discharge = river_by_date.get(
                forecast_date
            )

            if not (

                self.valid_number(precipitation)

                and self.valid_number(discharge)

            ):

                skipped_dates.append({

                    "date": forecast_date,

                    "reason": (
                        "Missing or invalid precipitation "
                        "or river discharge."
                    )

                })

                continue

            features = {

                "precipitation_sum":
                    float(precipitation),

                "river_discharge":
                    float(discharge),

                "latitude":
                    float(location["latitude"]),

                "longitude":
                    float(location["longitude"])

            }

            prediction = self.model_service.predict(

                "flood",

                features

            )

            predicted_class = int(
                prediction["predicted_class"]
            )

            flood_score = float(

                prediction["class_scores"]["1"]

            )

            if predicted_class not in (0, 1):

                raise ValueError(
                    "Unexpected flood model class."
                )

            if not 0 <= flood_score <= 1:

                raise ValueError(
                    "Invalid flood model score."
                )

            daily_predictions.append({

                "date": forecast_date,

                "precipitation_mm":
                    float(precipitation),

                "rainfall_mm":
                    weather.get("rainfall_mm"),

                "river_discharge_m3s":
                    float(discharge),

                "predicted_class":
                    predicted_class,

                "prediction_label": (

                    "Flood-associated conditions"

                    if predicted_class == 1

                    else "Background-like conditions"

                ),

                "model_score":
                    float(prediction["model_score"]),

                "flood_class_score":
                    flood_score

            })

        if not daily_predictions:

            raise ValueError(
                "No matching valid forecast days."
            )

        flagged_dates = [

            item["date"]

            for item in daily_predictions

            if item["predicted_class"] == 1

        ]

        highest = max(

            daily_predictions,

            key=lambda item: item["flood_class_score"]

        )

        return {

            "location_id": location["location_id"],

            "location_name": location["location_name"],

            "state": location["state"],

            "latitude": location["latitude"],

            "longitude": location["longitude"],

            "screening_index":
                candidate["screening_index"],

            "screening_reasons":
                candidate["screening_reasons"],

            "assessment_status": (

                "partial"

                if skipped_dates

                else "success"

            ),

            "forecast_days_requested":
                len(location["daily_forecast"]),

            "forecast_days_analyzed":
                len(daily_predictions),

            "flood_associated_days":
                len(flagged_dates),

            "flagged_dates":
                flagged_dates,

            "highest_flood_class_score":
                highest["flood_class_score"],

            "highest_score_date":
                highest["date"],

            "peak_river_discharge_m3s": max(

                item["river_discharge_m3s"]

                for item in daily_predictions

            ),

            "weather_fetched_at":
                location.get("weather_fetched_at"),

            "river_fetched_at":
                river.get("fetched_at"),

            "river_grid_location":
                river.get("river_grid_location"),

            "river_retrieval_status":
                retrieval_status,

            "daily_predictions":
                daily_predictions,

            "skipped_dates":
                skipped_dates,

            "confirmed_disaster": False,

            "experimental": True

        }

    def assess_national_flood(
        self,
        national_result,
        allow_live_fetch=False
    ):

        with self.lock:

            return self.run_assessment(

                national_result,

                allow_live_fetch

            )

    def run_assessment(
        self,
        national_result,
        allow_live_fetch
    ):

        started = time.monotonic()

        weather = national_result["weather"]

        screening = national_result["screening"]

        forecast_days = national_result["forecast_days"]

        all_candidates = screening[
            "candidates"
        ]["flood"]

        selected = sorted(

            all_candidates,

            key=lambda item: item["screening_index"],

            reverse=True

        )[:self.max_candidates]

        weather_by_id = {

            item["location_id"]: item

            for item in weather["locations"]

        }

        assessments = []

        errors = []

        live_count = 0

        cached_count = 0

        provider_stopped = False

        for candidate in selected:

            location_id = candidate["location_id"]

            location = weather_by_id.get(location_id)

            try:

                if location is None:

                    raise ValueError(
                        "Candidate weather data unavailable."
                    )

                daily = location.get(
                    "daily_forecast", []
                )

                expected_dates = [

                    (
                        date.fromisoformat(self.today())

                        + timedelta(days=index)

                    ).isoformat()

                    for index in range(forecast_days)

                ]

                if [

                    item["date"]

                    for item in daily

                ] != expected_dates:

                    raise ValueError(
                        "Weather forecast is outdated."
                    )

                fetched_at = location.get(
                    "weather_fetched_at"
                )

                if not fetched_at:

                    raise ValueError(
                        "Weather retrieval timestamp missing."
                    )

                fetched = datetime.fromisoformat(
                    fetched_at
                )

                age_hours = (

                    datetime.now(timezone.utc) - fetched

                ).total_seconds() / 3600

                if not 0 <= age_hours < self.cache_hours:

                    raise ValueError(
                        "Weather forecast is stale."
                    )

                river, retrieval_status = (
                    self.get_river_data(

                        location,

                        forecast_days,

                        allow_live_fetch=(
                            allow_live_fetch
                            and not provider_stopped
                        )

                    )
                )

                if retrieval_status == "live":

                    live_count += 1

                else:

                    cached_count += 1

                assessment = self.predict_location(

                    location,

                    candidate,

                    river,

                    retrieval_status

                )

                assessments.append(assessment)

            except Exception as error:

                status_code = (
                    self.retry_service.get_status_code(
                        error
                    )
                )

                if (

                    status_code in (429, 500, 502, 503, 504)

                    or self.retry_service.is_retryable(error)

                ):

                    provider_stopped = True

                errors.append({

                    "location_id": location_id,

                    "location_name":
                        candidate["location_name"],

                    "state":
                        candidate["state"],

                    "error": str(error)

                })

        assessments.sort(

            key=lambda item:
                item["highest_flood_class_score"],

            reverse=True

        )

        flagged_locations = [

            item

            for item in assessments

            if item["flood_associated_days"] > 0

        ]

        partial_count = sum(

            item["assessment_status"] == "partial"

            for item in assessments

        )

        screened_count = screening[
            "summary"
        ]["locations_screened"]

        if screened_count == 0:

            status = "unavailable"

            message = (
                "Fresh national weather data unavailable."
            )

        elif not selected:

            status = "no_screening_candidates"

            message = (
                "No locations met the rainfall screening "
                "thresholds. No flood ML assessment "
                "was performed."
            )

        elif not assessments:

            status = "failed"

            message = (
                "No selected candidates could be assessed."
            )

        elif (

            errors

            or partial_count

            or len(all_candidates) > len(selected)

            or national_result["status"] != "success"

        ):

            status = "partial"

            message = (
                "National flood assessment has "
                "incomplete coverage."
            )

        else:

            status = "success"

            message = (
                "Selected flood candidates assessed."
            )

        return {

            "status": status,

            "disaster_type": "flood",

            "country": "India",

            "generated_at": self.now(),

            "forecast_days": forecast_days,

            "summary": {

                "districts_weather_screened":
                    screened_count,

                "weather_coverage_percentage":
                    screening["summary"][
                        "coverage_percentage"
                    ],

                "flood_screening_candidates":
                    len(all_candidates),

                "selected_candidates":
                    len(selected),

                "unselected_candidates":
                    len(all_candidates) - len(selected),

                "locations_assessed":
                    len(assessments),

                "locations_failed":
                    len(errors),

                "partial_location_assessments":
                    partial_count,

                "flood_associated_locations":
                    len(flagged_locations),

                "daily_predictions_generated": sum(

                    item["forecast_days_analyzed"]

                    for item in assessments

                ),

                "live_river_locations":
                    live_count,

                "cached_river_locations":
                    cached_count,

                "overall_assessment":
                    message

            },

            "assessments": assessments,

            "flagged_locations": flagged_locations,

            "errors": errors,

            "api_budget": self.budget.get_usage(

                provider=self.PROVIDER

            ),

            "execution_time_seconds": round(

                time.monotonic() - started,

                2

            ),

            "data_sources": [

                "Open-Meteo Weather Forecast API",

                self.SOURCE,

                "DisasterGuard AI XGBoost flood model"

            ],

            "ml_used": bool(assessments),

            "provider_stopped": provider_stopped,

            "forecast_accuracy_validated": False,

            "source_compatibility_validated": False,

            "daily_time_alignment_validated": False,

            "nationwide_complete_coverage": False,

            "experimental": True,

            "disclaimer": (

                "Experimental rainfall-screened flood "
                "classification. Model scores are not "
                "calibrated flood probabilities. "
                "Rainfall screening can miss upstream "
                "river flooding. River grid suitability, "
                "training data compatibility and UTC/IST "
                "daily aggregation alignment have not "
                "been fully validated. Unassessed locations "
                "must not be interpreted as safe."

            )

        }


national_flood_service = NationalFloodService()
