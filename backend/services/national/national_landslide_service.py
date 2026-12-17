
import os
import math
import time
import json
import hashlib
import requests

from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from threading import Lock

from dotenv import load_dotenv

from backend.services.landslide_forecast_prediction import (
    landslide_forecast_prediction
)

from backend.services.national.national_cache import (
    national_cache
)

from backend.services.national.api_budget import (
    NationalAPIBudget
)


load_dotenv()


class NationalLandslideService:

    PROVIDER = "national_landslide_assessment"

    TIMEZONE = ZoneInfo("Asia/Kolkata")

    def __init__(
        self,
        prediction_service=None,
        cache=None,
        budget=None
    ):

        self.prediction_service = (
            prediction_service
            or landslide_forecast_prediction
        )

        self.cache = cache or national_cache

        self.max_candidates = int(
            os.getenv(
                "NATIONAL_MAX_LANDSLIDE_CANDIDATES",
                "20"
            )
        )

        self.daily_limit = int(
            os.getenv(
                "NATIONAL_LANDSLIDE_DAILY_LOCATION_LIMIT",
                "100"
            )
        )

        self.cache_hours = float(
            os.getenv(
                "NATIONAL_LANDSLIDE_CACHE_HOURS",
                "12"
            )
        )

        self.request_interval = float(
            os.getenv(
                "NATIONAL_LANDSLIDE_REQUEST_INTERVAL_SECONDS",
                "3"
            )
        )

        if not 1 <= self.max_candidates <= 100:

            raise ValueError(
                "Invalid landslide candidate limit."
            )

        if self.daily_limit < 1:

            raise ValueError(
                "Invalid daily location limit."
            )

        if (
            not math.isfinite(self.cache_hours)
            or self.cache_hours <= 0
        ):

            raise ValueError(
                "Invalid landslide cache duration."
            )

        if (
            not math.isfinite(self.request_interval)
            or self.request_interval < 3
        ):

            raise ValueError(
                "Request interval must be at least 3 seconds."
            )

        self.budget = budget or NationalAPIBudget(
            daily_limit=self.daily_limit
        )

        self.lock = Lock()

        self.last_request_time = None

    @staticmethod
    def now():

        return datetime.now(timezone.utc)

    def today(self):

        return datetime.now(
            self.TIMEZONE
        ).date()

    def expected_dates(self, forecast_days):

        return [

            (
                self.today() + timedelta(days=index)
            ).isoformat()

            for index in range(forecast_days)

        ]

    @staticmethod
    def valid_number(value):

        try:

            return math.isfinite(float(value))

        except (TypeError, ValueError):

            return False

    def get_cache_key(
        self,
        location,
        forecast_days
    ):

        identity = {

            "location_id":
                location["location_id"],

            "latitude":
                float(location["latitude"]),

            "longitude":
                float(location["longitude"]),

            "forecast_days":
                forecast_days,

            "timezone":
                "Asia/Kolkata"

        }

        encoded = json.dumps(
            identity,
            sort_keys=True
        ).encode()

        digest = hashlib.sha256(
            encoded
        ).hexdigest()

        return f"national_landslide_v1:{digest}"

    def validate_prediction(
        self,
        prediction,
        forecast_days
    ):

        if prediction.get("disaster") != "landslide":

            raise ValueError(
                "Invalid landslide prediction response."
            )

        daily = prediction.get(
            "daily_predictions", []
        )

        if not daily:

            raise ValueError(
                "No landslide predictions available."
            )

        dates = [

            item["assessment_date"]

            for item in daily

        ]

        if dates != self.expected_dates(forecast_days):

            raise ValueError(
                "Landslide forecast dates are incomplete "
                "or outdated."
            )

        for item in daily:

            if item["predicted_class"] not in (0, 1):

                raise ValueError(
                    "Invalid landslide classification."
                )

            features = item.get(
                "input_features", {}
            )

            if (
                item["feature_count"] != 22
                or len(features) != 22
            ):

                raise ValueError(
                    "Expected 22 landslide features."
                )

            if not all(

                self.valid_number(value)

                for value in features.values()

            ):

                raise ValueError(
                    "Invalid landslide feature values."
                )

            for score_name in [

                "model_score",

                "landslide_class_score"

            ]:

                score = item[score_name]

                if (
                    not self.valid_number(score)
                    or not 0 <= float(score) <= 1
                ):

                    raise ValueError(
                        f"Invalid score: {score_name}"
                    )

            assessment_date = datetime.fromisoformat(
                item["assessment_date"]
            ).date()

            start_date = datetime.fromisoformat(
                item["weather_start_date"]
            ).date()

            end_date = datetime.fromisoformat(
                item["weather_end_date"]
            ).date()

            if start_date != (
                assessment_date - timedelta(days=15)
            ):

                raise ValueError(
                    "Invalid rolling weather start date."
                )

            if end_date != (
                assessment_date - timedelta(days=1)
            ):

                raise ValueError(
                    "Invalid rolling weather end date."
                )

        # Validate JSON before saving to cache.

        json.dumps(
            prediction,
            allow_nan=False
        )

        return True

    def wait_for_request_interval(self):

        if self.last_request_time is not None:

            elapsed = (
                time.monotonic()
                - self.last_request_time
            )

            remaining = (
                self.request_interval - elapsed
            )

            if remaining > 0:

                time.sleep(remaining)

        self.last_request_time = time.monotonic()

    def get_location_prediction(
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

            try:

                data = cached["data"]

                self.validate_prediction(

                    data,

                    forecast_days

                )

                return data, "cached"

            except (
                ValueError,
                TypeError,
                KeyError
            ):

                pass

        if not allow_live_fetch:

            raise RuntimeError(
                "Fresh landslide cache unavailable. "
                "Live retrieval is disabled."
            )

        reservation = self.budget.reserve_request(

            1,

            provider=self.PROVIDER

        )

        if not reservation["allowed"]:

            raise RuntimeError(
                "National landslide daily budget exhausted."
            )

        self.wait_for_request_interval()

        print(

            "[NATIONAL LANDSLIDE] Assessing:",

            location["location_name"],

            "|",

            location["state"]

        )

        prediction = (
            self.prediction_service
            .predict_landslide_forecast(

                latitude=float(location["latitude"]),

                longitude=float(location["longitude"]),

                forecast_days=forecast_days

            )
        )

        self.validate_prediction(

            prediction,

            forecast_days

        )

        prediction["fetched_at"] = (
            self.now().isoformat()
        )

        self.cache.set(

            cache_key,

            prediction,

            ttl_hours=self.cache_hours

        )

        return prediction, "live"

    def validate_weather(
        self,
        location,
        forecast_days
    ):

        dates = [

            day["date"]

            for day in location.get(
                "daily_forecast", []
            )

        ]

        if dates != self.expected_dates(
            forecast_days
        ):

            raise ValueError(
                "District weather forecast is outdated "
                "or incomplete."
            )

        age = location.get("cache_age_hours")

        if age is not None:

            if (
                not self.valid_number(age)
                or float(age) < 0
                or float(age) >= self.cache_hours
            ):

                raise ValueError(
                    "District weather cache is outdated."
                )

    def format_assessment(
        self,
        location,
        candidate,
        prediction,
        retrieval_status
    ):

        daily_predictions = []

        for day in prediction["daily_predictions"]:

            # Keep the national response compact.
            # Full model inputs remain in the cache.

            daily_predictions.append({

                key: value

                for key, value in day.items()

                if key != "input_features"

            })

        flagged_dates = [

            day["assessment_date"]

            for day in daily_predictions

            if day["predicted_class"] == 1

        ]

        highest_day = max(

            daily_predictions,

            key=lambda day:
                day["landslide_class_score"]

        )

        return {

            "location_id":
                location["location_id"],

            "location_name":
                location["location_name"],

            "state":
                location["state"],

            "latitude":
                float(location["latitude"]),

            "longitude":
                float(location["longitude"]),

            "screening_index":
                candidate["screening_index"],

            "screening_reasons":
                candidate.get(
                    "screening_reasons", []
                ),

            "screening_flagged_dates":
                candidate.get(
                    "flagged_dates", []
                ),

            "assessment_status":
                "success",

            "forecast_start_date":
                prediction["forecast_start_date"],

            "forecast_end_date":
                prediction["forecast_end_date"],

            "forecast_days_requested":
                prediction["summary"][
                    "forecast_days_requested"
                ],

            "forecast_days_analyzed":
                len(daily_predictions),

            "landslide_associated_days":
                len(flagged_dates),

            "flagged_dates":
                flagged_dates,

            "highest_landslide_class_score":
                highest_day["landslide_class_score"],

            "highest_score_date":
                highest_day["assessment_date"],

            "terrain_features":
                prediction["terrain_features"],

            "daily_predictions":
                daily_predictions,

            "soil_moisture_method":
                prediction["soil_moisture_method"],

            "fetched_at":
                prediction.get("fetched_at"),

            "retrieval_status":
                retrieval_status,

            "source_compatibility_validated":
                False,

            "forecast_accuracy_validated":
                False,

            "confirmed_disaster":
                False,

            "experimental":
                True

        }

    @staticmethod
    def should_stop_provider(error):

        if isinstance(

            error,

            (
                requests.exceptions.Timeout,

                requests.exceptions.ConnectionError

            )

        ):

            return True

        response = getattr(
            error,
            "response",
            None
        )

        if response is not None:

            return response.status_code in (

                429,

                500,

                502,

                503,

                504

            )

        return False

    def assess_national_landslides(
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

        forecast_days = national_result.get(
            "forecast_days", 7
        )

        if (
            type(forecast_days) is not int
            or not 1 <= forecast_days <= 7
        ):

            raise ValueError(
                "Forecast days must be between 1 and 7."
            )

        national_summary = national_result.get(
            "summary", {}
        )

        screening = national_result.get(
            "screening", {}
        )

        candidates = screening.get(
            "candidates", {}
        ).get("landslide", [])

        weather_locations = national_result.get(
            "weather", {}
        ).get("locations", [])

        weather_lookup = {

            location["location_id"]: location

            for location in weather_locations

        }

        districts_screened = national_summary.get(
            "districts_screened", 0
        )

        coverage = national_summary.get(
            "coverage_percentage", 0
        )

        # Prioritize rainfall screening indicators.
        # Screening index is not a probability.

        ordered_candidates = sorted(

            candidates,

            key=lambda item:
                float(item["screening_index"]),

            reverse=True

        )

        selected = ordered_candidates[
            :self.max_candidates
        ]

        assessments = []

        errors = []

        data_sources = set()

        provider_stopped = False

        live_locations = 0

        cached_locations = 0

        for index, candidate in enumerate(
            selected,
            start=1
        ):

            location_id = candidate["location_id"]

            print(

                f"[NATIONAL LANDSLIDE] "
                f"Candidate {index}/{len(selected)}"

            )

            try:

                location = weather_lookup.get(
                    location_id
                )

                if location is None:

                    raise ValueError(
                        "District weather unavailable."
                    )

                self.validate_weather(

                    location,

                    forecast_days

                )

                prediction, retrieval_status = (
                    self.get_location_prediction(

                        location,

                        forecast_days,

                        allow_live_fetch=(
                            allow_live_fetch
                            and not provider_stopped
                        )

                    )
                )

                assessment = self.format_assessment(

                    location,

                    candidate,

                    prediction,

                    retrieval_status

                )

                assessments.append(assessment)

                data_sources.update(
                    prediction.get(
                        "data_sources", []
                    )
                )

                if retrieval_status == "live":

                    live_locations += 1

                else:

                    cached_locations += 1

            except Exception as error:

                errors.append({

                    "location_id":
                        location_id,

                    "location_name":
                        candidate.get("location_name"),

                    "state":
                        candidate.get("state"),

                    "error":
                        str(error)

                })

                if self.should_stop_provider(error):

                    provider_stopped = True

                    print(
                        "[NATIONAL LANDSLIDE] "
                        "Provider temporarily unavailable. "
                        "Continuing with cache-only retrieval."
                    )

        flagged_locations = [

            item

            for item in assessments

            if item["landslide_associated_days"] > 0

        ]

        flagged_locations.sort(

            key=lambda item:
                item["highest_landslide_class_score"],

            reverse=True

        )

        flagged_states = sorted({

            item["state"]

            for item in flagged_locations

        })

        if districts_screened == 0:

            status = "unavailable"

            overall_assessment = (
                "No usable national weather screening "
                "data is available."
            )

        elif not candidates:

            status = "no_screening_candidates"

            overall_assessment = (
                "No landslide rainfall screening "
                "candidates were identified among "
                "the screened locations."
            )

        elif not assessments:

            status = "failed"

            overall_assessment = (
                "Landslide screening candidates exist, "
                "but detailed assessments are unavailable."
            )

        elif errors:

            status = "partial"

            overall_assessment = (
                "Some detailed landslide assessments "
                "could not be completed."
            )

        else:

            status = "success"

            overall_assessment = (
                "Detailed landslide classifications "
                "completed for selected candidates."
            )

        return {

            "status":
                status,

            "disaster_type":
                "landslide",

            "country":
                "India",

            "generated_at":
                self.now().isoformat(),

            "forecast_days":
                forecast_days,

            "summary": {

                "districts_weather_screened":
                    districts_screened,

                "weather_coverage_percentage":
                    coverage,

                "landslide_screening_candidates":
                    len(candidates),

                "selected_candidates":
                    len(selected),

                "unselected_candidates":
                    len(candidates) - len(selected),

                "locations_assessed":
                    len(assessments),

                "locations_failed":
                    len(errors),

                "landslide_associated_locations":
                    len(flagged_locations),

                "landslide_associated_states":
                    flagged_states,

                "daily_predictions_generated":
                    sum(
                        item["forecast_days_analyzed"]
                        for item in assessments
                    ),

                "live_locations":
                    live_locations,

                "cached_locations":
                    cached_locations,

                "overall_assessment":
                    overall_assessment

            },

            "assessments":
                assessments,

            "flagged_locations":
                flagged_locations,

            "errors":
                errors,

            "api_budget":
                self.budget.get_usage(
                    provider=self.PROVIDER
                ),

            "provider_stopped":
                provider_stopped,

            "execution_time_seconds":
                round(
                    time.monotonic() - started,
                    2
                ),

            "data_sources":
                sorted(data_sources),

            "model":
                "XGBoost",

            "ml_used":
                bool(assessments),

            "model_feature_count":
                22,

            "source_compatibility_validated":
                False,

            "forecast_accuracy_validated":
                False,

            "nationwide_complete_coverage":
                False,

            "experimental":
                True,

            "disclaimer": (

                "Detailed landslide assessments are "
                "limited to selected rainfall screening "
                "candidates. Other locations may also "
                "experience landslides. District "
                "representative points do not describe "
                "all local terrain conditions. Forecast "
                "soil moisture differs from the historical "
                "training source. Model scores are not "
                "calibrated landslide probabilities. "
                "Assessment windows exclude weather "
                "on the assessment date itself. "
                "This is not an official warning or "
                "a guarantee of safety. Follow official "
                "warnings and local authorities."

            )

        }


national_landslide_service = NationalLandslideService()
