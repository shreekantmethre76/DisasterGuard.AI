
import os
import time
import math

from copy import deepcopy
from datetime import datetime, timezone
from threading import Lock
from concurrent.futures import ThreadPoolExecutor

from dotenv import load_dotenv

from backend.services.cyclone_forecast_service import (
    cyclone_forecast_service
)

from backend.services.cyclone_track_analysis import (
    cyclone_track_analysis
)

from backend.services.national.location_service import (
    district_location_service
)

from backend.services.national.national_cache import (
    national_cache
)


load_dotenv()


class NationalCycloneService:

    SOURCE = "GDACS"

    def __init__(
        self,
        cyclone_service=None,
        track_service=None,
        location_service=None,
        cache=None
    ):

        self.cyclone_service = (
            cyclone_service or cyclone_forecast_service
        )

        self.track_service = (
            track_service or cyclone_track_analysis
        )

        self.location_service = (
            location_service or district_location_service
        )

        self.cache = cache or national_cache

        self.past_days = int(
            os.getenv(
                "NATIONAL_CYCLONE_PAST_DAYS",
                "30"
            )
        )

        self.cache_minutes = float(
            os.getenv(
                "NATIONAL_CYCLONE_CACHE_MINUTES",
                "15"
            )
        )

        self.max_workers = int(
            os.getenv(
                "NATIONAL_CYCLONE_MAX_WORKERS",
                "4"
            )
        )

        self.boundaries = {

            "min_latitude": float(
                os.getenv(
                    "NATIONAL_CYCLONE_MIN_LATITUDE",
                    "-10"
                )
            ),

            "max_latitude": float(
                os.getenv(
                    "NATIONAL_CYCLONE_MAX_LATITUDE",
                    "38"
                )
            ),

            "min_longitude": float(
                os.getenv(
                    "NATIONAL_CYCLONE_MIN_LONGITUDE",
                    "40"
                )
            ),

            "max_longitude": float(
                os.getenv(
                    "NATIONAL_CYCLONE_MAX_LONGITUDE",
                    "110"
                )
            )
        }

        if not 1 <= self.past_days <= 90:
            raise ValueError("Invalid monitoring period.")

        if not 1 <= self.max_workers <= 4:
            raise ValueError("Invalid worker count.")

        if (
            not math.isfinite(self.cache_minutes)
            or self.cache_minutes <= 0
        ):
            raise ValueError("Invalid cache duration.")

        if not (
            -90
            <= self.boundaries["min_latitude"]
            < self.boundaries["max_latitude"]
            <= 90
        ):
            raise ValueError("Invalid latitude boundaries.")

        if not (
            -180
            <= self.boundaries["min_longitude"]
            < self.boundaries["max_longitude"]
            <= 180
        ):
            raise ValueError("Invalid longitude boundaries.")

        self.lock = Lock()

    @staticmethod
    def now():

        return datetime.now(timezone.utc)

    def get_cache_key(self):

        boundaries = ":".join(
            str(value)
            for value in self.boundaries.values()
        )

        return (
            "national_cyclone_v1:"
            f"{self.past_days}:{boundaries}"
        )

    def is_regional_cyclone(self, event):

        latitude = float(event["latitude"])

        longitude = float(event["longitude"])

        return (

            self.boundaries["min_latitude"]
            <= latitude
            <= self.boundaries["max_latitude"]

            and

            self.boundaries["min_longitude"]
            <= longitude
            <= self.boundaries["max_longitude"]

        )

    def fetch_cyclone_geometry(self, event):

        try:

            error = (
                self.cyclone_service.fetch_event_geometry(
                    event
                )
            )

            return error

        except Exception as error:

            event["track_data"] = None

            return {

                "event_id": event.get("event_id"),

                "error": str(error)

            }

    def fetch_national_cyclones(self):

        print("Retrieving GDACS cyclone records...")

        events = self.cyclone_service.get_recent_cyclones(
            past_days=self.past_days
        )

        if not isinstance(events, list):

            raise ValueError(
                "Invalid cyclone event response."
            )

        current_events = []

        seen_ids = set()

        event_errors = []

        for event in events:

            if event.get("is_current") is not True:
                continue

            event_id = event.get("event_id")

            if event_id is None:

                event_errors.append({
                    "error": "Missing cyclone event ID."
                })

                continue

            if event_id in seen_ids:

                event_errors.append({
                    "event_id": event_id,
                    "error": "Duplicate cyclone event."
                })

                continue

            seen_ids.add(event_id)

            current_events.append(
                deepcopy(event)
            )

        regional_events = []

        outside_region = []

        for event in current_events:

            try:

                if self.is_regional_cyclone(event):

                    regional_events.append(event)

                else:

                    outside_region.append(event)

            except (ValueError, TypeError, KeyError) as error:

                event_errors.append({

                    "event_id": event.get("event_id"),

                    "error": str(error)

                })

        geometry_errors = []

        if regional_events:

            print(
                "Retrieving geometry for",
                len(regional_events),
                "regional cyclones..."
            )

            workers = min(
                self.max_workers,
                len(regional_events)
            )

            with ThreadPoolExecutor(
                max_workers=workers
            ) as executor:

                errors = list(
                    executor.map(
                        self.fetch_cyclone_geometry,
                        regional_events
                    )
                )

            geometry_errors = [

                error

                for error in errors

                if error is not None

            ]

        return {

            "fetched_at": self.now().isoformat(),

            "recent_global_records": len(events),

            "current_global_cyclones": len(
                current_events
            ),

            "regional_cyclones": regional_events,

            "outside_region_cyclones": outside_region,

            "geometry_errors": geometry_errors,

            "event_errors": event_errors

        }

    def get_cyclone_data(
        self,
        allow_live_fetch=False
    ):

        cache_key = self.get_cache_key()

        cached = self.cache.get(cache_key)

        if cached is not None:

            return cached["data"], "cached"

        if not allow_live_fetch:

            raise RuntimeError(
                "Fresh cyclone cache unavailable. "
                "Live retrieval is disabled."
            )

        data = self.fetch_national_cyclones()

        self.cache.set(

            cache_key,

            data,

            ttl_hours=self.cache_minutes / 60

        )

        return data, "live"

    @staticmethod
    def get_weather_lookup(national_result):

        if not national_result:

            return {}

        weather = national_result.get(
            "weather", {}
        )

        return {

            location["location_id"]: location

            for location in weather.get(
                "locations", []
            )

        }

    def analyze_district(
        self,
        event,
        location,
        weather_lookup
    ):

        latitude = float(location["latitude"])

        longitude = float(location["longitude"])

        distance = (
            self.cyclone_service.calculate_distance(

                latitude,

                longitude,

                event["latitude"],

                event["longitude"]

            )
        )

        # Existing analysis requires this field.

        event_for_analysis = {

            **event,

            "centroid_distance_km":
                round(distance, 2)

        }

        analysis = self.track_service.analyze_cyclone(

            event_for_analysis,

            latitude,

            longitude

        )

        summary = analysis.get("summary", {})

        inside_wind = summary.get(
            "inside_any_wind_polygon"
        )

        inside_cone = summary.get(
            "inside_forecast_cone"
        )

        track_distance = summary.get(
            "minimum_track_distance_km"
        )

        wind_distance = summary.get(
            "minimum_wind_polygon_distance_km"
        )

        exposure_reasons = []

        if inside_wind is True:

            exposure_reasons.append(
                "District monitoring point intersects "
                "an available wind polygon."
            )

        if inside_cone is True:

            exposure_reasons.append(
                "District monitoring point intersects "
                "an available forecast cone."
            )

        if (
            track_distance is not None
            and track_distance <= 100
        ):

            exposure_reasons.append(
                "District monitoring point is within "
                "100 km of an available track geometry."
            )

        weather = weather_lookup.get(
            location["location_id"]
        )

        weather_summary = (
            weather.get("summary")
            if weather else None
        )

        return {

            "location_id": location["location_id"],

            "location_name": location["location_name"],

            "state": location["state"],

            "latitude": latitude,

            "longitude": longitude,

            "event_id": event["event_id"],

            "cyclone_name": event.get("name"),

            "centroid_distance_km":
                round(distance, 2),

            "minimum_track_distance_km":
                track_distance,

            "minimum_wind_polygon_distance_km":
                wind_distance,

            "inside_wind_polygon": inside_wind,

            "inside_forecast_cone": inside_cone,

            "geometry_status": analysis.get("status"),

            "geometry_records_skipped":
                summary.get(
                    "geometry_records_skipped"
                ),

            "geometry_records_repaired":
                summary.get(
                    "geometry_records_repaired"
                ),

            "potential_exposure":
                bool(exposure_reasons),

            "exposure_reasons": exposure_reasons,

            "weather_available": weather is not None,

            "weather_summary": weather_summary,

            "confirmed_impact": False,

            "experimental": True

        }

    def assess_national_cyclones(
        self,
        national_result=None,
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

        locations = (
            self.location_service
            .get_locations_by_disaster("cyclone")
        )

        weather_lookup = self.get_weather_lookup(
            national_result
        )

        try:

            data, retrieval_status = (
                self.get_cyclone_data(
                    allow_live_fetch
                )
            )

        except Exception as error:

            return {

                "status": "unavailable",

                "disaster_type": "cyclone",

                "country": "India",

                "generated_at":
                    self.now().isoformat(),

                "fetched_at": None,

                "retrieval_status": "unavailable",

                "summary": None,

                "regional_cyclones": [],

                "potentially_exposed_districts": [],

                "provider_error": str(error),

                "ml_used": False,

                "data_sources": [],

                "disclaimer": (
                    "Cyclone data unavailable. "
                    "Cyclone activity cannot be ruled out."
                )

            }

        regional_events = data["regional_cyclones"]

        district_assessments = []

        assessment_errors = []

        unavailable_pairs = 0

        partial_pairs = 0

        for event in regional_events:

            print(
                "Analyzing district monitoring points:",
                event.get("name")
            )

            for location in locations:

                try:

                    result = self.analyze_district(

                        event,

                        location,

                        weather_lookup

                    )

                    geometry_status = result[
                        "geometry_status"
                    ]

                    if geometry_status == (
                        "geometry_unavailable"
                    ):

                        unavailable_pairs += 1

                    elif geometry_status != "completed":

                        partial_pairs += 1

                    district_assessments.append(result)

                except Exception as error:

                    assessment_errors.append({

                        "event_id":
                            event.get("event_id"),

                        "location_id":
                            location["location_id"],

                        "error": str(error)

                    })

        exposed = [

            item

            for item in district_assessments

            if item["potential_exposure"]

        ]

        exposed.sort(

            key=lambda item: (

                not bool(item["inside_wind_polygon"]),

                not bool(item["inside_forecast_cone"]),

                item["centroid_distance_km"]

            )

        )

        exposed_district_ids = {

            item["location_id"]

            for item in exposed

        }

        exposed_states = sorted({

            item["state"]

            for item in exposed

        })

        geometry_errors = data["geometry_errors"]

        event_errors = data["event_errors"]

        if (

            geometry_errors

            or event_errors

            or assessment_errors

            or unavailable_pairs

            or partial_pairs

        ):

            status = "partial"

        elif not regional_events:

            status = "no_regional_cyclones"

        else:

            status = "success"

        if status == "no_regional_cyclones":

            overall_assessment = (
                "No provider-current cyclone centroids "
                "were found within the configured region."
            )

        elif status == "partial":

            overall_assessment = (
                "Cyclone assessment has incomplete "
                "event or geometry coverage."
            )

        else:

            overall_assessment = (
                f"{len(regional_events)} regional cyclone "
                "records analyzed using available geometry."
            )

        data_sources = ["GDACS"]

        if weather_lookup:

            data_sources.append(
                "Open-Meteo Weather Forecast API"
            )

        return {

            "status": status,

            "disaster_type": "cyclone",

            "country": "India",

            "generated_at":
                self.now().isoformat(),

            "fetched_at": data["fetched_at"],

            "retrieval_status": retrieval_status,

            "monitoring_boundaries": self.boundaries,

            "summary": {

                "recent_global_cyclone_records":
                    data["recent_global_records"],

                "current_global_cyclones":
                    data["current_global_cyclones"],

                "current_regional_cyclones":
                    len(regional_events),

                "current_cyclones_outside_region":
                    len(
                        data["outside_region_cyclones"]
                    ),

                "configured_districts":
                    len(locations),

                "districts_with_weather":
                    sum(
                        location["location_id"]
                        in weather_lookup
                        for location in locations
                    ),

                "district_event_pairs_expected":
                    len(locations) * len(regional_events),

                "district_event_pairs_processed":
                    len(district_assessments),

                "geometry_unavailable_pairs":
                    unavailable_pairs,

                "partial_geometry_pairs":
                    partial_pairs,

                "potentially_exposed_districts":
                    len(exposed_district_ids),

                "potentially_exposed_states":
                    exposed_states,

                "geometry_errors":
                    len(geometry_errors),

                "assessment_errors":
                    len(assessment_errors),

                "overall_assessment":
                    overall_assessment

            },

            "regional_cyclones": regional_events,

            "outside_region_cyclones":
                data["outside_region_cyclones"],

            "potentially_exposed_districts": exposed,

            "district_assessments": district_assessments,

            "geometry_errors": geometry_errors,

            "event_errors": event_errors,

            "assessment_errors": assessment_errors,

            "ml_used": False,

            "ml_prediction": {

                "available": False,

                "model": "XGBoost",

                "reason": (
                    "Compatible previous cyclone wind "
                    "and central pressure measurements "
                    "are not established."
                )

            },

            "data_sources": data_sources,

            "execution_time_seconds": round(

                time.monotonic() - started,

                2

            ),

            "nationwide_complete_coverage": False,

            "experimental": True,

            "disclaimer": (

                "Cyclones are selected using reported "
                "centroids within a regional rectangle. "
                "Cyclones outside this region may still "
                "affect India. District assessments use "
                "representative points, not entire "
                "district boundaries. Track geometries "
                "may contain historical and forecast "
                "segments. Geometry intersections and "
                "100 km track proximity are experimental "
                "screening indicators, not confirmed "
                "impacts or official danger boundaries. "
                "Weather conditions are not necessarily "
                "caused by a cyclone. Follow official "
                "IMD warnings and local authorities."

            )

        }


national_cyclone_service = NationalCycloneService()
