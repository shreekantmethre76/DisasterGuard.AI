
import time

from datetime import datetime, timezone
from threading import Lock

from backend.services.national.national_weather_monitor import (
    national_weather_monitor
)

from backend.services.national.national_flood_service import (
    national_flood_service
)

from backend.services.national.national_earthquake_service import (
    national_earthquake_service
)

from backend.services.national.national_cyclone_service import (
    national_cyclone_service
)

from backend.services.national.national_landslide_service import (
    national_landslide_service
)


class NationalAssessmentService:

    def __init__(
        self,
        weather=None,
        flood=None,
        earthquake=None,
        cyclone=None,
        landslide=None
    ):

        self.weather = weather or national_weather_monitor

        self.flood = flood or national_flood_service

        self.earthquake = (
            earthquake or national_earthquake_service
        )

        self.cyclone = cyclone or national_cyclone_service

        self.landslide = (
            landslide or national_landslide_service
        )

        self.lock = Lock()

    @staticmethod
    def now():

        return datetime.now(timezone.utc).isoformat()

    def execute_service(self, name, operation):

        started = time.monotonic()

        print(
            f"\n[NATIONAL ASSESSMENT] Starting {name}..."
        )

        try:

            result = operation()

            if not isinstance(result, dict):

                raise ValueError(
                    "Invalid service response."
                )

            if "status" not in result:

                raise ValueError(
                    "Missing service status."
                )

        except Exception as error:

            result = {

                "status": "unavailable",

                "service": name,

                "summary": None,

                "error": str(error),

                "generated_at": self.now()

            }

        result["service_execution_seconds"] = round(

            time.monotonic() - started,

            2

        )

        print(

            f"[NATIONAL ASSESSMENT] {name}: "

            f"{result['status']} | "

            f"{result['service_execution_seconds']} seconds"

        )

        return result

    @staticmethod
    def get_summary(result):

        return result.get("summary") or {}

    @staticmethod
    def get_metric(result, key):

        if result.get("status") in (

            "failed",

            "unavailable",

            "busy"

        ):

            return None

        summary = result.get("summary") or {}

        return summary.get(key)

    def create_empty_weather(self, forecast_days):

        return {

            "status": "unavailable",

            "forecast_days": forecast_days,

            "summary": {

                "configured_districts": 786,

                "districts_with_weather": 0,

                "districts_screened": 0,

                "coverage_percentage": 0

            },

            "weather": {

                "locations": []

            },

            "screening": {

                "candidates": {

                    "flood": [],

                    "landslide": [],

                    "strong_wind": []

                }

            }

        }

    def create_map_points(
        self,
        weather,
        flood,
        earthquake,
        cyclone,
        landslide
    ):

        points = []

        # Flood-associated environmental classifications.

        for item in flood.get("flagged_locations", []):

            points.append({

                "disaster_type": "flood",

                "name": item["location_name"],

                "state": item.get("state"),

                "latitude": item["latitude"],

                "longitude": item["longitude"],

                "category": "experimental_outlook",

                "flagged_dates": item.get(
                    "flagged_dates", []
                ),

                "model_score": item.get(
                    "highest_flood_class_score"
                ),

                "confirmed_disaster": False

            })

        # Recorded earthquake events.

        for item in earthquake.get("earthquakes", []):

            points.append({

                "disaster_type": "earthquake",

                "name": item.get("place"),

                "latitude": item["latitude"],

                "longitude": item["longitude"],

                "category": "recorded_event",

                "event_id": item.get("event_id"),

                "magnitude": item.get("magnitude"),

                "depth_km": item.get("depth_km"),

                "event_time": item.get("event_time"),

                "source": "USGS"

            })

        # Provider-current cyclone centroids.

        for item in cyclone.get("regional_cyclones", []):

            points.append({

                "disaster_type": "cyclone",

                "name": item.get("name"),

                "latitude": item["latitude"],

                "longitude": item["longitude"],

                "category": "reported_cyclone_centroid",

                "event_id": item.get("event_id"),

                "alert_level": item.get("alert_level"),

                "maximum_wind_kmh": item.get(
                    "maximum_wind_kmh"
                ),

                "source": "GDACS"

            })

        # Potential cyclone exposure at district points.

        for item in cyclone.get(
            "potentially_exposed_districts", []
        ):

            points.append({

                "disaster_type": "cyclone",

                "name": item["location_name"],

                "state": item.get("state"),

                "latitude": item["latitude"],

                "longitude": item["longitude"],

                "category": "potential_exposure",

                "cyclone_name": item.get(
                    "cyclone_name"
                ),

                "exposure_reasons": item.get(
                    "exposure_reasons", []
                ),

                "confirmed_disaster": False

            })

        # Landslide-associated classifications.

        for item in landslide.get(
            "flagged_locations", []
        ):

            points.append({

                "disaster_type": "landslide",

                "name": item["location_name"],

                "state": item.get("state"),

                "latitude": item["latitude"],

                "longitude": item["longitude"],

                "category": "experimental_outlook",

                "flagged_dates": item.get(
                    "flagged_dates", []
                ),

                "model_score": item.get(
                    "highest_landslide_class_score"
                ),

                "confirmed_disaster": False

            })

        # Strong wind screening is not cyclone detection.

        screening = weather.get("screening") or {}

        candidates = screening.get("candidates") or {}

        for item in candidates.get("strong_wind", []):

            points.append({

                "disaster_type": "strong_wind",

                "name": item["location_name"],

                "state": item.get("state"),

                "latitude": item["latitude"],

                "longitude": item["longitude"],

                "category": "weather_screening",

                "flagged_dates": item.get(
                    "flagged_dates", []
                ),

                "weather_metrics": item.get(
                    "weather_metrics", {}
                ),

                "confirmed_disaster": False

            })

        return points

    def create_summary(self, results):

        weather = results["weather"]

        flood = results["flood"]

        earthquake = results["earthquake"]

        cyclone = results["cyclone"]

        landslide = results["landslide"]

        weather_summary = self.get_summary(weather)

        return {

            "configured_districts":

                weather_summary.get(
                    "configured_districts", 786
                ),

            "districts_with_weather":

                weather_summary.get(
                    "districts_with_weather", 0
                ),

            "districts_screened":

                weather_summary.get(
                    "districts_screened", 0
                ),

            "weather_coverage_percentage":

                weather_summary.get(
                    "coverage_percentage", 0
                ),

            "flood_screening_candidates":

                self.get_metric(
                    flood,
                    "flood_screening_candidates"
                ),

            "flood_locations_assessed":

                self.get_metric(
                    flood,
                    "locations_assessed"
                ),

            "flood_associated_locations":

                self.get_metric(
                    flood,
                    "flood_associated_locations"
                ),

            "earthquakes_recorded":

                self.get_metric(
                    earthquake,
                    "events_analyzed"
                ),

            "earthquakes_last_24_hours":

                self.get_metric(
                    earthquake,
                    "events_last_24_hours"
                ),

            "maximum_recorded_magnitude":

                self.get_metric(
                    earthquake,
                    "maximum_magnitude"
                ),

            "current_regional_cyclones":

                self.get_metric(
                    cyclone,
                    "current_regional_cyclones"
                ),

            "cyclone_potentially_exposed_districts":

                self.get_metric(
                    cyclone,
                    "potentially_exposed_districts"
                ),

            "landslide_screening_candidates":

                self.get_metric(
                    landslide,
                    "landslide_screening_candidates"
                ),

            "landslide_locations_assessed":

                self.get_metric(
                    landslide,
                    "locations_assessed"
                ),

            "landslide_associated_locations":

                self.get_metric(
                    landslide,
                    "landslide_associated_locations"
                ),

            "strong_wind_candidates":

                self.get_metric(
                    weather,
                    "strong_wind_candidates"
                )

        }

    def assess_india(
        self,
        forecast_days=7,
        allow_live_fetch=False
    ):

        if (
            type(forecast_days) is not int
            or not 1 <= forecast_days <= 7
        ):

            raise ValueError(
                "Forecast days must be between 1 and 7."
            )

        if type(allow_live_fetch) is not bool:

            raise ValueError(
                "allow_live_fetch must be boolean."
            )

        if not self.lock.acquire(blocking=False):

            return {

                "status": "busy",

                "message": (
                    "A national assessment is already running."
                ),

                "generated_at": self.now()

            }

        try:

            return self.run_assessment(

                forecast_days,

                allow_live_fetch

            )

        finally:

            self.lock.release()

    def run_assessment(
        self,
        forecast_days,
        allow_live_fetch
    ):

        started = time.monotonic()

        started_at = self.now()

        print("=" * 65)

        print("DISASTERGUARD AI - NATIONAL ASSESSMENT")

        print("=" * 65)

        # 1. Retrieve national weather once.

        weather = self.execute_service(

            "weather",

            lambda: self.weather.run_monitoring(

                forecast_days=forecast_days,

                allow_live_fetch=allow_live_fetch

            )

        )

        weather_input = weather

        if (
            "weather" not in weather
            or "screening" not in weather
        ):

            weather_input = self.create_empty_weather(
                forecast_days
            )

        # 2. Flood assessment.

        flood = self.execute_service(

            "flood",

            lambda: self.flood.assess_national_flood(

                weather_input,

                allow_live_fetch=allow_live_fetch

            )

        )

        # 3. Recorded earthquake assessment.

        earthquake = self.execute_service(

            "earthquake",

            lambda: self.earthquake
            .assess_national_earthquakes(

                allow_live_fetch=allow_live_fetch

            )

        )

        # 4. Cyclone assessment.

        cyclone = self.execute_service(

            "cyclone",

            lambda: self.cyclone
            .assess_national_cyclones(

                national_result=weather_input,

                allow_live_fetch=allow_live_fetch

            )

        )

        # 5. Landslide assessment.

        landslide = self.execute_service(

            "landslide",

            lambda: self.landslide
            .assess_national_landslides(

                weather_input,

                allow_live_fetch=allow_live_fetch

            )

        )

        results = {

            "weather": weather,

            "flood": flood,

            "earthquake": earthquake,

            "cyclone": cyclone,

            "landslide": landslide

        }

        successful_statuses = {

            "success",

            "no_screening_candidates",

            "no_regional_cyclones"

        }

        service_status = {

            name: result["status"]

            for name, result in results.items()

        }

        completed = [

            name

            for name, status in service_status.items()

            if status in successful_statuses

        ]

        incomplete = [

            name

            for name, status in service_status.items()

            if status not in successful_statuses

        ]

        available = [

            name

            for name, status in service_status.items()

            if status in successful_statuses
            or status == "partial"

        ]

        summary = self.create_summary(results)

        if not available:

            overall_status = "unavailable"

        elif (
            incomplete
            or summary["weather_coverage_percentage"] < 100
        ):

            overall_status = "partial"

        else:

            overall_status = "success"

        map_points = self.create_map_points(

            weather,

            flood,

            earthquake,

            cyclone,

            landslide

        )

        data_sources = set()

        for result in results.values():

            sources = result.get("data_sources") or []

            for source in sources:

                if isinstance(source, str):

                    data_sources.add(source)

            source = result.get("source")

            if isinstance(source, str):

                data_sources.add(source)

        if summary["districts_with_weather"] > 0:

            data_sources.add(
                "Open-Meteo Weather Forecast API"
            )

        return {

            "status": overall_status,

            "country": "India",

            "monitoring_mode": "district",

            "started_at": started_at,

            "generated_at": self.now(),

            "forecast_days": forecast_days,

            "live_fetch_allowed": allow_live_fetch,

            "summary": summary,

            "service_status": service_status,

            "completed_services": completed,

            "incomplete_services": incomplete,

            "services": results,

            "map_points": map_points,

            "map_point_count": len(map_points),

            "data_sources": sorted(data_sources),

            "execution_time_seconds": round(

                time.monotonic() - started,

                2

            ),

            "future_earthquake_prediction_available":
                False,

            "forecast_accuracy_validated": False,

            "nationwide_complete_coverage": False,

            "experimental": True,

            "disclaimer": (

                "National monitoring uses representative "
                "district points and available external "
                "provider data. Flood and landslide results "
                "are experimental environmental "
                "classifications, not confirmed disasters "
                "or calibrated probabilities. Earthquake "
                "records describe observed events, not "
                "future earthquake predictions. Cyclone "
                "information is based on available GDACS "
                "records and geometry. Missing data and "
                "unflagged locations do not guarantee "
                "safety. Follow official disaster warnings."

            )

        }


national_assessment_service = NationalAssessmentService()
