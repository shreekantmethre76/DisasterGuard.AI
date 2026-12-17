
import os
import math
import time
import requests

from datetime import datetime, timezone, timedelta
from threading import Lock

from dotenv import load_dotenv

from backend.services.earthquake_service import (
    earthquake_service
)

from backend.services.national.national_cache import (
    national_cache
)


load_dotenv()


class NationalEarthquakeService:

    API_URL = (
        "https://earthquake.usgs.gov/fdsnws/event/1/query"
    )

    SOURCE = "USGS Earthquake Catalog"

    BOUNDARIES = {
        "minlatitude": 6,
        "maxlatitude": 38,
        "minlongitude": 68,
        "maxlongitude": 98
    }

    def __init__(
        self,
        cache=None,
        model_service=None
    ):

        self.cache = cache or national_cache

        self.model_service = (
            model_service or earthquake_service
        )

        self.past_days = int(
            os.getenv(
                "NATIONAL_EARTHQUAKE_PAST_DAYS",
                "30"
            )
        )

        self.min_magnitude = float(
            os.getenv(
                "NATIONAL_EARTHQUAKE_MIN_MAGNITUDE",
                "2.5"
            )
        )

        self.max_events = int(
            os.getenv(
                "NATIONAL_EARTHQUAKE_MAX_EVENTS",
                "2000"
            )
        )

        self.cache_minutes = float(
            os.getenv(
                "NATIONAL_EARTHQUAKE_CACHE_MINUTES",
                "15"
            )
        )

        if not 1 <= self.past_days <= 30:
            raise ValueError("Invalid monitoring period.")

        if not 1 <= self.max_events <= 2000:
            raise ValueError("Invalid event limit.")

        if (
            not math.isfinite(self.min_magnitude)
            or self.min_magnitude < 0
        ):
            raise ValueError("Invalid minimum magnitude.")

        if (
            not math.isfinite(self.cache_minutes)
            or self.cache_minutes <= 0
        ):
            raise ValueError("Invalid cache duration.")

        self.lock = Lock()

    @staticmethod
    def now():

        return datetime.now(timezone.utc)

    def get_cache_key(self):

        return (
            "national_earthquake_v1:"
            f"{self.past_days}:"
            f"{self.min_magnitude}:"
            f"{self.max_events}"
        )

    def fetch_earthquakes(self):

        now = self.now()

        start = now - timedelta(
            days=self.past_days
        )

        params = {

            "format": "geojson",

            "starttime": start.isoformat(),

            "endtime": now.isoformat(),

            "minmagnitude": self.min_magnitude,

            "eventtype": "earthquake",

            "orderby": "time",

            "limit": self.max_events,

            **self.BOUNDARIES

        }

        response = requests.get(

            self.API_URL,

            params=params,

            timeout=(10, 30)

        )

        response.raise_for_status()

        data = response.json()

        if data.get("type") != "FeatureCollection":

            raise ValueError(
                "Invalid USGS response."
            )

        if not isinstance(
            data.get("features"), list
        ):

            raise ValueError(
                "Earthquake records missing."
            )

        if len(data["features"]) > self.max_events:

            raise ValueError(
                "Unexpected earthquake event count."
            )

        return {

            "fetched_at": now.isoformat(),

            "start_time": start.isoformat(),

            "features": data["features"]

        }

    @staticmethod
    def get_magnitude_class(magnitude):

        if magnitude < 4:
            return 0

        if magnitude < 5:
            return 1

        if magnitude < 6:
            return 2

        return 3

    @staticmethod
    def get_magnitude_label(magnitude):

        if magnitude < 4:
            return "Below magnitude 4"

        if magnitude < 5:
            return "Magnitude 4 to below 5"

        if magnitude < 6:
            return "Magnitude 5 to below 6"

        return "Magnitude 6 and above"

    def process_event(self, feature):

        properties = feature["properties"]

        geometry = feature["geometry"]

        if geometry["type"] != "Point":

            raise ValueError(
                "Invalid earthquake geometry."
            )

        longitude, latitude, depth = (
            geometry["coordinates"]
        )

        longitude = float(longitude)

        latitude = float(latitude)

        depth = float(depth)

        magnitude = float(properties["mag"])

        timestamp = float(properties["time"])

        if not all(
            math.isfinite(value)
            for value in [
                longitude,
                latitude,
                depth,
                magnitude,
                timestamp
            ]
        ):

            raise ValueError(
                "Invalid earthquake values."
            )

        if not (
            self.BOUNDARIES["minlatitude"]
            <= latitude
            <= self.BOUNDARIES["maxlatitude"]
        ):

            raise ValueError(
                "Latitude outside monitoring area."
            )

        if not (
            self.BOUNDARIES["minlongitude"]
            <= longitude
            <= self.BOUNDARIES["maxlongitude"]
        ):

            raise ValueError(
                "Longitude outside monitoring area."
            )

        event_time = datetime.fromtimestamp(

            timestamp / 1000,

            tz=timezone.utc

        )

        event_id = str(feature["id"])

        if not event_id.strip():

            raise ValueError("Missing event ID.")

        return {

            "event_id": event_id,

            "place": (
                properties.get("place")
                or "Unknown location"
            ),

            "magnitude": magnitude,

            "latitude": latitude,

            "longitude": longitude,

            "depth_km": depth,

            "event_time": event_time.isoformat(),

            "year": event_time.year,

            "month": event_time.month,

            "hour": event_time.hour,

            "actual_class":
                self.get_magnitude_class(magnitude),

            "magnitude_label":
                self.get_magnitude_label(magnitude),

            "status": properties.get("status"),

            "url": properties.get("url"),

            "source": self.SOURCE

        }

    def analyze_with_model(self, events):

        predictions = []

        errors = []

        for event in events:

            try:

                prediction = (
                    self.model_service.predict_earthquake(
                        event
                    )
                )

                predictions.append({

                    "event_id": event["event_id"],

                    "actual_magnitude":
                        event["magnitude"],

                    "actual_class":
                        event["actual_class"],

                    "prediction": prediction

                })

            except Exception as error:

                errors.append({

                    "event_id": event["event_id"],

                    "error": str(error)

                })

        return {

            "model": "XGBoost",

            "analysis_type":
                "Recorded-event magnitude classification",

            "predictions_generated":
                len(predictions),

            "prediction_errors":
                len(errors),

            "predictions": predictions,

            "errors": errors,

            "future_prediction_available": False

        }

    def create_summary(self, events, reference_time):

        distribution = {

            "below_4": 0,

            "4_to_below_5": 0,

            "5_to_below_6": 0,

            "6_and_above": 0

        }

        class_keys = [

            "below_4",

            "4_to_below_5",

            "5_to_below_6",

            "6_and_above"

        ]

        last_24_hours = 0

        last_7_days = 0

        for event in events:

            distribution[
                class_keys[event["actual_class"]]
            ] += 1

            event_time = datetime.fromisoformat(
                event["event_time"]
            )

            age = reference_time - event_time

            if timedelta(0) <= age <= timedelta(hours=24):

                last_24_hours += 1

            if timedelta(0) <= age <= timedelta(days=7):

                last_7_days += 1

        strongest = max(

            events,

            key=lambda item: item["magnitude"],

            default=None

        )

        latest = max(

            events,

            key=lambda item: item["event_time"],

            default=None

        )

        return {

            "events_analyzed": len(events),

            "events_last_24_hours":
                last_24_hours,

            "events_last_7_days":
                last_7_days,

            "events_magnitude_5_plus": sum(

                event["magnitude"] >= 5

                for event in events

            ),

            "events_magnitude_6_plus": sum(

                event["magnitude"] >= 6

                for event in events

            ),

            "maximum_magnitude": (

                strongest["magnitude"]

                if strongest else None

            ),

            "average_magnitude": (

                round(

                    sum(
                        event["magnitude"]
                        for event in events
                    ) / len(events),

                    2

                )

                if events else None

            ),

            "average_depth_km": (

                round(

                    sum(
                        event["depth_km"]
                        for event in events
                    ) / len(events),

                    2

                )

                if events else None

            ),

            "magnitude_distribution":
                distribution,

            "strongest_earthquake":
                strongest,

            "latest_earthquake":
                latest

        }

    def assess_national_earthquakes(
        self,
        allow_live_fetch=False
    ):

        with self.lock:

            return self.run_assessment(
                allow_live_fetch
            )

    def run_assessment(
        self,
        allow_live_fetch
    ):

        started = time.monotonic()

        cache_key = self.get_cache_key()

        cached = self.cache.get(cache_key)

        retrieval_status = "unavailable"

        raw_data = None

        provider_error = None

        if cached is not None:

            raw_data = cached["data"]

            retrieval_status = "cached"

        elif allow_live_fetch:

            try:

                raw_data = self.fetch_earthquakes()

                self.cache.set(

                    cache_key,

                    raw_data,

                    ttl_hours=self.cache_minutes / 60

                )

                retrieval_status = "live"

            except Exception as error:

                provider_error = str(error)

        else:

            provider_error = (
                "Fresh earthquake cache unavailable. "
                "Live retrieval is disabled."
            )

        if raw_data is None:

            return {

                "status": "unavailable",

                "disaster_type": "earthquake",

                "country": "India",

                "monitoring_area":
                    "India and surrounding region",

                "generated_at":
                    self.now().isoformat(),

                "fetched_at": None,

                "retrieval_status":
                    retrieval_status,

                "summary": None,

                "earthquakes": [],

                "ml_used": False,

                "future_prediction_available": False,

                "provider_error":
                    provider_error,

                "source": self.SOURCE,

                "disclaimer": (
                    "Earthquake data unavailable. "
                    "This does not indicate absence "
                    "of earthquakes."
                )

            }

        events = []

        skipped = []

        seen_ids = set()

        reference_time = datetime.fromisoformat(
            raw_data["fetched_at"]
        )

        start_time = datetime.fromisoformat(
            raw_data["start_time"]
        )

        for feature in raw_data["features"]:

            try:

                event = self.process_event(feature)

                event_time = datetime.fromisoformat(
                    event["event_time"]
                )

                if not start_time <= event_time <= reference_time:

                    raise ValueError(
                        "Event outside monitoring period."
                    )

                if event["magnitude"] < self.min_magnitude:

                    raise ValueError(
                        "Event below minimum magnitude."
                    )

                if event["event_id"] in seen_ids:

                    raise ValueError(
                        "Duplicate earthquake event."
                    )

                seen_ids.add(event["event_id"])

                events.append(event)

            except Exception as error:

                skipped.append({

                    "event_id": feature.get("id"),

                    "error": str(error)

                })

        events.sort(

            key=lambda item: item["event_time"],

            reverse=True

        )

        summary = self.create_summary(

            events,

            reference_time

        )

        summary["events_returned"] = len(
            raw_data["features"]
        )

        summary["events_skipped"] = len(skipped)

        summary["event_limit_reached"] = (

            len(raw_data["features"])
            >= self.max_events

        )

        ml_analysis = self.analyze_with_model(events)

        if (

            skipped

            or summary["event_limit_reached"]

            or ml_analysis["prediction_errors"]

        ):

            status = "partial"

        else:

            status = "success"

        if events:

            summary["overall_assessment"] = (
                "Recent recorded earthquake activity "
                "is available for the monitoring region."
            )

        else:

            summary["overall_assessment"] = (
                "No valid earthquake records were found "
                "within the selected query parameters."
            )

        return {

            "status": status,

            "disaster_type": "earthquake",

            "country": "India",

            "monitoring_area":
                "India and surrounding region",

            "generated_at":
                self.now().isoformat(),

            "fetched_at":
                raw_data["fetched_at"],

            "retrieval_status":
                retrieval_status,

            "search_parameters": {

                "past_days": self.past_days,

                "minimum_magnitude":
                    self.min_magnitude,

                "maximum_events":
                    self.max_events,

                "boundaries": self.BOUNDARIES

            },

            "summary": summary,

            "earthquakes": events,

            "skipped_events": skipped,

            "ml_analysis": ml_analysis,

            "ml_used": (
                ml_analysis["predictions_generated"] > 0
            ),

            "future_prediction_available": False,

            "source": self.SOURCE,

            "execution_time_seconds": round(

                time.monotonic() - started,

                2

            ),

            "disclaimer": (

                "This assessment describes recorded "
                "earthquake events, not future earthquake "
                "predictions. The monitoring rectangle "
                "includes neighboring countries. "
                "Reported magnitudes may be revised. "
                "USGS observations are the primary source; "
                "ML classifications are experimental. "
                "No recorded events does not mean "
                "there is no earthquake hazard."

            )

        }


national_earthquake_service = (
    NationalEarthquakeService()
)
