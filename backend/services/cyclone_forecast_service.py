
import math
import time
import requests

from copy import deepcopy
from threading import Lock
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from backend.services.forecast_service import forecast_service


class CycloneForecastService:

    BASE_URL = "https://www.gdacs.org/gdacsapi/api"

    # API configuration
    REQUEST_TIMEOUT = (5, 20)
    GEOMETRY_TIMEOUT = (5, 10)

    MAX_ATTEMPTS = 2
    RETRY_DELAY = 1

    # Cache configuration
    CACHE_TTL = 300
    MAX_CACHE_ENTRIES = 100

    # Parallel geometry requests
    MAX_WORKERS = 4

    def __init__(self):

        self.cache = {}
        self.cache_lock = Lock()

    # ==================================================
    # GDACS API WITH RETRY AND CACHING
    # ==================================================

    def fetch_data(self, endpoint, params):

        cache_key = (
            endpoint,
            tuple(sorted(params.items()))
        )

        now = time.monotonic()

        # Check existing cache.

        with self.cache_lock:

            cached = self.cache.get(cache_key)

            if cached:

                cached_at, cached_data = cached

                if now - cached_at < self.CACHE_TTL:

                    print(f"GDACS cache hit: {endpoint}")

                    return deepcopy(cached_data)

                del self.cache[cache_key]

        # Optional geometry requests use shorter timeouts.

        is_geometry = (
            "getgeometry" in endpoint.lower()
        )

        timeout = (
            self.GEOMETRY_TIMEOUT
            if is_geometry
            else self.REQUEST_TIMEOUT
        )

        attempts = (
            1
            if is_geometry
            else self.MAX_ATTEMPTS
        )

        last_error = None

        for attempt in range(1, attempts + 1):

            start = time.monotonic()

            try:

                print(
                    f"GDACS request: {endpoint} | "
                    f"Attempt {attempt}/{attempts}"
                )

                response = requests.get(
                    f"{self.BASE_URL}/{endpoint}",
                    params=params,
                    timeout=timeout
                )

                response.raise_for_status()

                data = response.json()

                # Validate before caching.

                self.get_features(data)

                with self.cache_lock:

                    if len(self.cache) >= self.MAX_CACHE_ENTRIES:

                        oldest_key = min(
                            self.cache,
                            key=lambda key: self.cache[key][0]
                        )

                        del self.cache[oldest_key]

                    self.cache[cache_key] = (
                        time.monotonic(),
                        deepcopy(data)
                    )

                print(
                    f"GDACS success: {endpoint} | "
                    f"{time.monotonic() - start:.2f} seconds"
                )

                return data

            except requests.exceptions.SSLError:

                raise

            except requests.exceptions.HTTPError as error:

                last_error = error

                status = (
                    error.response.status_code
                    if error.response is not None
                    else None
                )

                # Retry temporary server errors only.

                if status not in [
                    408, 429, 500, 502, 503, 504
                ]:
                    raise

            except (
                requests.exceptions.Timeout,
                requests.exceptions.ConnectionError
            ) as error:

                last_error = error

            print(
                f"GDACS attempt {attempt} failed: "
                f"{last_error}"
            )

            if attempt < attempts:

                print("Retrying GDACS request...")

                time.sleep(self.RETRY_DELAY)

        if last_error is not None:

            raise last_error

        raise RuntimeError("GDACS request failed.")

    # ==================================================
    # VALIDATE GDACS RESPONSE
    # ==================================================

    def get_features(self, data):

        if not isinstance(data, dict):

            raise ValueError("Invalid GDACS response.")

        if data.get("type") == "Feature":

            return [data]

        if data.get("type") == "FeatureCollection":

            features = data.get("features")

            if not isinstance(features, list):

                raise ValueError(
                    "Invalid GDACS features."
                )

            if not all(
                isinstance(feature, dict)
                for feature in features
            ):

                raise ValueError(
                    "Invalid GDACS feature records."
                )

            return features

        raise ValueError(
            "Unexpected GDACS response format."
        )

    # ==================================================
    # HAVERSINE DISTANCE
    # ==================================================

    def calculate_distance(
        self,
        lat1,
        lon1,
        lat2,
        lon2
    ):

        radius = 6371

        lat1 = math.radians(lat1)
        lat2 = math.radians(lat2)

        dlat = lat2 - lat1

        dlon = math.radians(lon2 - lon1)

        a = (
            math.sin(dlat / 2) ** 2
            + math.cos(lat1)
            * math.cos(lat2)
            * math.sin(dlon / 2) ** 2
        )

        a = min(1, max(0, a))

        return radius * 2 * math.asin(
            math.sqrt(a)
        )

    # ==================================================
    # GET RECENT CYCLONES
    # ==================================================

    def get_recent_cyclones(self, past_days=30):

        if not 1 <= past_days <= 90:

            raise ValueError(
                "Past days must be between 1 and 90."
            )

        today = datetime.now(timezone.utc).date()

        start_date = today - timedelta(
            days=past_days
        )

        data = self.fetch_data(
            "Events/geteventlist/SEARCH",
            {
                "eventlist": "TC",
                "fromdate": start_date.isoformat(),
                "todate": today.isoformat(),
                "alertlevel": "green;orange;red"
            }
        )

        events = []

        for feature in self.get_features(data):

            props = feature.get("properties") or {}

            geometry = feature.get("geometry") or {}

            coordinates = geometry.get("coordinates")

            if (
                geometry.get("type") != "Point"
                or not coordinates
                or len(coordinates) < 2
            ):

                continue

            try:

                longitude = float(coordinates[0])

                latitude = float(coordinates[1])

                if not (
                    -90 <= latitude <= 90
                    and -180 <= longitude <= 180
                ):

                    continue

            except (TypeError, ValueError):

                continue

            severity = props.get("severitydata") or {}

            current = (
                str(props.get("iscurrent", "false"))
                .strip()
                .lower() == "true"
            )

            maximum_wind = (
                severity.get("severity")
                if severity.get("severityunit") == "km/h"
                else None
            )

            events.append({

                "event_id": props.get("eventid"),

                "episode_id": props.get("episodeid"),

                "name": props.get("eventname"),

                "latitude": latitude,

                "longitude": longitude,

                "coordinate_type": "Reported centroid",

                "alert_level": props.get("alertlevel"),

                "is_current": current,

                "country": props.get("country"),

                "start_date": props.get("fromdate"),

                "end_date": props.get("todate"),

                "last_updated": props.get("datemodified"),

                "maximum_wind_kmh": maximum_wind,

                "severity_description":
                    severity.get("severitytext"),

                "source_agency": props.get("source"),

                "report_url":
                    (props.get("url") or {}).get("report")
            })

        return events

    # ==================================================
    # GET CYCLONE DETAILS
    # ==================================================

    def get_cyclone_details(self, event_id):

        data = self.fetch_data(
            "events/geteventdata",
            {
                "eventtype": "TC",
                "eventid": event_id
            }
        )

        features = self.get_features(data)

        if not features:

            raise ValueError(
                "Cyclone details unavailable."
            )

        return features[0]

    # ==================================================
    # GET CYCLONE GEOMETRY
    # ==================================================

    def get_cyclone_geometry(
        self,
        event_id,
        episode_id=None
    ):

        params = {
            "eventtype": "TC",
            "eventid": event_id
        }

        if episode_id is not None:

            params["episodeid"] = episode_id

        data = self.fetch_data(
            "polygons/getgeometry",
            params
        )

        features = self.get_features(data)

        track_lines = []

        wind_polygons = []

        forecast_cones = []

        dated_geometry = []

        for feature in features:

            geometry = feature.get("geometry") or {}

            props = feature.get("properties") or {}

            geometry_type = geometry.get("type")

            feature_class = str(
                props.get("Class", "")
            )

            record = {

                "geometry": geometry,

                "class": feature_class,

                "date": props.get("polygondate"),

                "label": props.get("polygonlabel"),

                "feature_type": props.get("featuretype")
            }

            # Cyclone track lines.

            if geometry_type in [
                "LineString",
                "MultiLineString"
            ]:

                track_lines.append(record)

            # Forecast cones.

            elif (
                feature_class == "Poly_Cones"
                and geometry_type in [
                    "Polygon",
                    "MultiPolygon"
                ]
            ):

                forecast_cones.append(record)

            # Wind coverage polygons.

            elif (
                geometry_type in [
                    "Polygon",
                    "MultiPolygon"
                ]
                and feature_class in [
                    "Poly_Green",
                    "Poly_Orange",
                    "Poly_Red"
                ]
            ):

                wind_polygons.append(record)

            if record["date"]:

                dated_geometry.append(record)

        dates = sorted({
            str(record["date"])
            for record in dated_geometry
        })

        return {

            "event_id": event_id,

            "episode_id": episode_id,

            "total_geometry_features": len(features),

            "track_line_count": len(track_lines),

            "wind_polygon_count": len(wind_polygons),

            "forecast_cone_count": len(forecast_cones),

            "geometry_dates": dates,

            "track_lines": track_lines,

            "wind_polygons": wind_polygons,

            "forecast_cones": forecast_cones,

            "source": "GDACS"
        }

    # ==================================================
    # FETCH INDIVIDUAL CYCLONE GEOMETRY
    # ==================================================

    def fetch_event_geometry(self, event):

        event_id = event.get("event_id")

        try:

            if event_id is None:

                raise ValueError(
                    "Missing cyclone event ID."
                )

            episode_id = event.get("episode_id")

            # Avoid unnecessary API requests.

            if episode_id is None:

                details = self.get_cyclone_details(
                    event_id
                )

                props = details.get("properties") or {}

                episode_id = props.get("episodeid")

            event["episode_id"] = episode_id

            track_data = self.get_cyclone_geometry(
                event_id,
                episode_id
            )

            event["track_data"] = track_data

            recognized_count = (
                track_data["track_line_count"]
                + track_data["wind_polygon_count"]
                + track_data["forecast_cone_count"]
            )

            if recognized_count == 0:

                return {

                    "event_id": event_id,

                    "error": "No recognized cyclone geometry."
                }

            return None

        except (
            requests.RequestException,
            ValueError,
            TypeError,
            KeyError
        ) as error:

            event["track_data"] = None

            print(
                f"Geometry unavailable for {event_id}: "
                f"{error}"
            )

            return {

                "event_id": event_id,

                "error": str(error)
            }

    # ==================================================
    # COMPLETE CYCLONE LOCATION ASSESSMENT
    # ==================================================

    def assess_location(
        self,
        latitude,
        longitude,
        forecast_days=7,
        search_radius_km=2000
    ):

        start_time = time.monotonic()

        # Validate input.

        if not -90 <= latitude <= 90:

            raise ValueError("Invalid latitude.")

        if not -180 <= longitude <= 180:

            raise ValueError("Invalid longitude.")

        if not 1 <= forecast_days <= 7:

            raise ValueError("Invalid forecast days.")

        if not 0 < search_radius_km <= 5000:

            raise ValueError("Invalid search radius.")

        # ----------------------------------------------
        # RETRIEVE CYCLONE EVENTS
        # ----------------------------------------------

        gdacs_available = True

        gdacs_error = None

        try:

            events = self.get_recent_cyclones()

        except (
            requests.RequestException,
            ValueError
        ) as error:

            gdacs_available = False

            gdacs_error = str(error)

            events = []

            print(
                "GDACS unavailable:",
                gdacs_error
            )

        current_events = [
            event
            for event in events
            if event["is_current"]
        ]

        # ----------------------------------------------
        # FIND NEARBY CYCLONES
        # ----------------------------------------------

        nearby_events = []

        for event in current_events:

            distance = self.calculate_distance(
                latitude,
                longitude,
                event["latitude"],
                event["longitude"]
            )

            if distance <= search_radius_km:

                nearby_events.append({

                    **event,

                    "centroid_distance_km":
                        round(distance, 2)
                })

        nearby_events.sort(
            key=lambda event:
                event["centroid_distance_km"]
        )

        # ----------------------------------------------
        # PARALLEL GEOMETRY RETRIEVAL
        # ----------------------------------------------

        geometry_errors = []

        if nearby_events:

            workers = min(
                self.MAX_WORKERS,
                len(nearby_events)
            )

            with ThreadPoolExecutor(
                max_workers=workers
            ) as executor:

                errors = list(
                    executor.map(
                        self.fetch_event_geometry,
                        nearby_events
                    )
                )

            geometry_errors = [
                error
                for error in errors
                if error is not None
            ]

        # ----------------------------------------------
        # LOCAL WEATHER FORECAST
        # ----------------------------------------------

        weather = forecast_service.get_forecast_summary(
            latitude=latitude,
            longitude=longitude,
            forecast_days=forecast_days
        )

        # ----------------------------------------------
        # DETERMINE ASSESSMENT STATUS
        # ----------------------------------------------

        geometry_complete = (

            gdacs_available

            and bool(nearby_events)

            and not geometry_errors

            and all(
                event.get("track_data")
                and (
                    event["track_data"]["track_line_count"]
                    + event["track_data"]["wind_polygon_count"]
                    + event["track_data"]["forecast_cone_count"]
                ) > 0
                for event in nearby_events
            )
        )

        if not gdacs_available:

            overall_assessment = (
                "Active cyclone information is unavailable. "
                "Only local weather information is available. "
                "Cyclone activity cannot be ruled out."
            )

            assessment_status = "weather_only"

        elif not nearby_events:

            overall_assessment = (
                "No provider-current cyclone centroids "
                "were found within the selected search radius. "
                "This does not guarantee safety."
            )

            assessment_status = "completed"

        elif not geometry_complete:

            overall_assessment = (
                f"{len(nearby_events)} current cyclone "
                "records found within the search radius. "
                "Some cyclone geometry information is "
                "unavailable. Local impact cannot be "
                "fully assessed."
            )

            assessment_status = "partial"

        else:

            overall_assessment = (
                f"{len(nearby_events)} current cyclone "
                "records found within the search radius. "
                "Available cyclone geometries were retrieved. "
                "Geometry coverage and validity may vary."
            )

            assessment_status = "completed"

        # ----------------------------------------------
        # DATA SOURCES
        # ----------------------------------------------

        data_sources = []

        if gdacs_available:

            data_sources.append("GDACS")

        data_sources.append(
            "Open-Meteo Weather Forecast API"
        )

        elapsed = round(
            time.monotonic() - start_time,
            2
        )

        print(
            f"Cyclone assessment completed in "
            f"{elapsed} seconds"
        )

        # ----------------------------------------------
        # FINAL ASSESSMENT RESPONSE
        # ----------------------------------------------

        return {

            "disaster": "cyclone",

            "assessment_status": assessment_status,

            "location": {

                "latitude": latitude,

                "longitude": longitude
            },

            "fetched_at": datetime.now(
                timezone.utc
            ).isoformat(),

            "search_radius_km": search_radius_km,

            "summary": {

                "gdacs_available": gdacs_available,

                "geometry_complete": geometry_complete,

                "recent_cyclone_records": (
                    len(events)
                    if gdacs_available
                    else None
                ),

                "current_cyclones_global": (
                    len(current_events)
                    if gdacs_available
                    else None
                ),

                "current_cyclones_within_radius": (
                    len(nearby_events)
                    if gdacs_available
                    else None
                ),

                "nearest_cyclone": (
                    nearby_events[0]["name"]
                    if nearby_events
                    else None
                ),

                "nearest_centroid_distance_km": (
                    nearby_events[0][
                        "centroid_distance_km"
                    ]
                    if nearby_events
                    else None
                ),

                "overall_assessment": overall_assessment
            },

            "provider_status": {

                "gdacs": (
                    "available"
                    if gdacs_available
                    else "unavailable"
                ),

                "gdacs_error": gdacs_error,

                "weather": "available",

                "cache_ttl_seconds": self.CACHE_TTL
            },

            "nearby_cyclones": nearby_events,

            "geometry_errors": geometry_errors,

            "local_weather_forecast": weather,

            "execution_time_seconds": elapsed,

            "ml_prediction": {

                "available": False,

                "model": "XGBoost",

                "reason": (
                    "Compatible previous cyclone wind "
                    "and central pressure observations "
                    "have not been established."
                )
            },

            "data_sources": data_sources,

            "disclaimer": (

                "Cyclone status is based on available "
                "provider records, which may be cached "
                "for up to five minutes. Distances are "
                "measured to reported event centroids, "
                "not necessarily current cyclone centres. "
                "Search radius is not a danger boundary. "
                "Geometry retrieval does not guarantee "
                "complete or valid cyclone coverage. "
                "Unavailable data does not indicate "
                "absence of cyclone activity. "
                "Local weather is not necessarily "
                "caused by a cyclone. This assessment "
                "is not an official warning. "
                "Follow IMD and local authorities."
            )
        }


# ======================================================
# SHARED SERVICE INSTANCE
# ======================================================

cyclone_forecast_service = CycloneForecastService()


# ======================================================
# TEST CYCLONE FORECAST SERVICE
# ======================================================

if __name__ == "__main__":

    print("=" * 70)

    print("DISASTERGUARD AI - CYCLONE FORECAST")

    print("=" * 70)

    for attempt in range(1, 3):

        print("\n" + "=" * 70)

        print(f"TEST ATTEMPT: {attempt}")

        print("=" * 70)

        start = time.monotonic()

        result = cyclone_forecast_service.assess_location(
            latitude=8.0883,
            longitude=77.5385,
            forecast_days=7,
            search_radius_km=2000
        )

        print("\nLocation: Kanyakumari, Tamil Nadu")

        print("\nASSESSMENT STATUS")

        print(result["assessment_status"])

        print("\nCYCLONE SUMMARY")

        for key, value in result["summary"].items():

            print(f"{key}: {value}")

        print("\nPROVIDER STATUS")

        for key, value in result["provider_status"].items():

            print(f"{key}: {value}")

        print("\nNEARBY CYCLONES")

        for event in result["nearby_cyclones"]:

            print("\nCyclone:", event["name"])

            print("Event ID:", event["event_id"])

            print("Episode ID:", event["episode_id"])

            print("GDACS alert:", event["alert_level"])

            print(
                "Reported maximum wind:",
                event["maximum_wind_kmh"],
                "km/h"
            )

            print(
                "Centroid distance:",
                event["centroid_distance_km"],
                "km"
            )

            print(
                "Last updated:",
                event["last_updated"]
            )

            track = event.get("track_data")

            if track:

                print(
                    "Track lines:",
                    track["track_line_count"]
                )

                print(
                    "Wind polygons:",
                    track["wind_polygon_count"]
                )

                print(
                    "Forecast cones:",
                    track["forecast_cone_count"]
                )

            else:

                print("Geometry unavailable.")

        if not result["summary"]["gdacs_available"]:

            print("Active cyclone data unavailable.")

        elif not result["nearby_cyclones"]:

            print(
                "No provider-current cyclone centroids "
                "found within the search radius."
            )

        print("\nLOCAL WEATHER FORECAST")

        for day in result[
            "local_weather_forecast"
        ]["daily_forecast"]:

            print(
                f"{day['date']} | "
                f"Rain: {day['rainfall_mm']} mm | "
                f"Wind: {day['max_wind_speed_kmh']} km/h | "
                f"Gusts: {day['max_wind_gusts_kmh']} km/h"
            )

        print("\nWEATHER SUMMARY")

        for key, value in result[
            "local_weather_forecast"
        ]["summary"].items():

            print(f"{key}: {value}")

        print("\nGEOMETRY ERRORS")

        print(result["geometry_errors"])

        print("\nML STATUS")

        print(result["ml_prediction"])

        print("\nDATA SOURCES")

        for source in result["data_sources"]:

            print(source)

        print(
            "\nExecution time:",
            round(time.monotonic() - start, 2),
            "seconds"
        )

        print("\nDISCLAIMER")

        print(result["disclaimer"])

    print("\n" + "=" * 70)

    print("CYCLONE FORECAST SERVICE TEST COMPLETED!")

    print("=" * 70)