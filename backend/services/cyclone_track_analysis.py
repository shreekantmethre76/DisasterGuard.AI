
import math
import numpy as np

from shapely import transform, make_valid
from shapely.geometry import Point, shape

from backend.services.cyclone_forecast_service import (
    cyclone_forecast_service
)


class CycloneTrackAnalysis:

    def project_geometry(
        self,
        geometry,
        latitude,
        longitude
    ):

        earth_radius = 6371.0

        latitude_factor = math.cos(
            math.radians(latitude)
        )

        def project(coordinates):

            coordinates = np.asarray(
                coordinates,
                dtype=float
            )

            lon = coordinates[:, 0]
            lat = coordinates[:, 1]

            delta_lon = (
                (lon - longitude + 180) % 360
            ) - 180

            x_km = (
                earth_radius
                * np.radians(delta_lon)
                * latitude_factor
            )

            y_km = (
                earth_radius
                * np.radians(lat - latitude)
            )

            return np.column_stack(
                (x_km, y_km)
            )

        return transform(
            geometry,
            project
        )

    def analyze_geometry(
        self,
        records,
        latitude,
        longitude
    ):

        results = []
        skipped = []
        repaired_count = 0

        for record in records:

            try:

                geometry = shape(record["geometry"])

                repaired = False

                original_type = geometry.geom_type

                if geometry.is_empty:

                    raise ValueError(
                        "Empty geometry."
                    )

                # Repair invalid provider geometries.

                if not geometry.is_valid:

                    geometry = make_valid(geometry)

                    repaired = True

                if geometry.is_empty:

                    raise ValueError(
                        "Geometry empty after repair."
                    )

                if not geometry.is_valid:

                    raise ValueError(
                        "Geometry remains invalid."
                    )

                # Preserve polygon geometry types.

                if original_type in [
                    "Polygon",
                    "MultiPolygon"
                ]:

                    if geometry.geom_type not in [
                        "Polygon",
                        "MultiPolygon"
                    ]:

                        raise ValueError(
                            "Repair did not produce "
                            "a valid polygon."
                        )

                # Convert coordinates into
                # approximate local kilometres.

                projected = self.project_geometry(
                    geometry,
                    latitude,
                    longitude
                )

                if not projected.is_valid:

                    raise ValueError(
                        "Invalid projected geometry."
                    )

                location = Point(0, 0)

                distance = projected.distance(
                    location
                )

                if not math.isfinite(distance):

                    raise ValueError(
                        "Invalid geometry distance."
                    )

                if repaired:

                    repaired_count += 1

                results.append({

                    "date": record.get("date"),

                    "class": record.get("class"),

                    "label": record.get("label"),

                    "feature_type":
                        record.get("feature_type"),

                    "geometry_type":
                        geometry.geom_type,

                    "geometry_repaired":
                        repaired,

                    "intersects_location":
                        bool(
                            projected.intersects(
                                location
                            )
                        ),

                    "approximate_distance_km":
                        round(float(distance), 2)

                })

            except Exception as error:

                skipped.append({

                    "date": record.get("date"),

                    "class": record.get("class"),

                    "label": record.get("label"),

                    "error": str(error)

                })

        return {

            "records_analyzed": len(results),

            "records_repaired": repaired_count,

            "records_skipped": len(skipped),

            "results": results,

            "skipped": skipped

        }

    def analyze_cyclone(
        self,
        event,
        latitude,
        longitude
    ):

        track_data = event.get("track_data")

        if not track_data:

            return {

                "event_id": event["event_id"],

                "name": event["name"],

                "status": "geometry_unavailable"

            }

        # Analyze cyclone track lines.

        tracks = self.analyze_geometry(
            track_data["track_lines"],
            latitude,
            longitude
        )

        # Analyze cyclone wind polygons.

        wind = self.analyze_geometry(
            track_data["wind_polygons"],
            latitude,
            longitude
        )

        # Analyze cyclone forecast cones.

        cones = self.analyze_geometry(
            track_data["forecast_cones"],
            latitude,
            longitude
        )

        # Find the nearest track geometry.

        closest_track = min(
            tracks["results"],
            key=lambda item:
                item["approximate_distance_km"],
            default=None
        )

        # Find the nearest wind polygon.

        closest_wind = min(
            wind["results"],
            key=lambda item:
                item["approximate_distance_km"],
            default=None
        )

        # Identify wind polygon intersections.

        wind_intersections = [

            item

            for item in wind["results"]

            if item["intersects_location"]

        ]

        # Identify forecast cone intersections.

        cone_intersections = [

            item

            for item in cones["results"]

            if item["intersects_location"]

        ]

        # Count skipped geometries.

        total_skipped = (

            tracks["records_skipped"]

            + wind["records_skipped"]

            + cones["records_skipped"]

        )

        # Count repaired geometries.

        total_repaired = (

            tracks["records_repaired"]

            + wind["records_repaired"]

            + cones["records_repaired"]

        )

        # Determine overall analysis status.

        if total_skipped:

            status = "partial_analysis"

        elif total_repaired:

            status = "completed_with_repairs"

        elif not (

            tracks["results"]

            or wind["results"]

            or cones["results"]

        ):

            status = "geometry_unavailable"

        else:

            status = "completed"

        # Determine forecast cone intersection.

        if cone_intersections:

            inside_forecast_cone = True

        elif (

            cones["records_analyzed"] > 0

            and cones["records_skipped"] == 0

            and cones["records_repaired"] == 0

        ):

            inside_forecast_cone = False

        else:

            inside_forecast_cone = None

        # Determine wind polygon intersection.

        if wind_intersections:

            inside_any_wind_polygon = True

        elif (

            wind["records_analyzed"] > 0

            and wind["records_skipped"] == 0

            and wind["records_repaired"] == 0

        ):

            inside_any_wind_polygon = False

        else:

            inside_any_wind_polygon = None

        return {

            "event_id": event["event_id"],

            "name": event["name"],

            "alert_level": event["alert_level"],

            "centroid_distance_km":
                event["centroid_distance_km"],

            "status": status,

            "summary": {

                "track_lines_analyzed":
                    tracks["records_analyzed"],

                "wind_polygons_analyzed":
                    wind["records_analyzed"],

                "forecast_cones_analyzed":
                    cones["records_analyzed"],

                "minimum_track_distance_km": (

                    closest_track[
                        "approximate_distance_km"
                    ]

                    if closest_track is not None

                    else None

                ),

                "minimum_wind_polygon_distance_km": (

                    closest_wind[
                        "approximate_distance_km"
                    ]

                    if closest_wind is not None

                    else None

                ),

                "inside_forecast_cone":
                    inside_forecast_cone,

                "inside_any_wind_polygon":
                    inside_any_wind_polygon,

                "wind_polygon_intersections":
                    len(wind_intersections),

                "geometry_records_repaired":
                    total_repaired,

                "geometry_records_skipped":
                    total_skipped

            },

            "closest_track_record":
                closest_track,

            "closest_wind_polygon":
                closest_wind,

            "wind_intersections":
                wind_intersections,

            "cone_intersections":
                cone_intersections,

            "track_analysis":
                tracks,

            "wind_analysis":
                wind,

            "cone_analysis":
                cones

        }

    def assess_location(
        self,
        latitude,
        longitude,
        forecast_days=7,
        search_radius_km=2000
    ):

        # Retrieve cyclone events and local weather.

        result = cyclone_forecast_service.assess_location(

            latitude=latitude,

            longitude=longitude,

            forecast_days=forecast_days,

            search_radius_km=search_radius_km

        )

        analyses = []

        # Analyze every selected cyclone.

        for event in result["nearby_cyclones"]:

            analysis = self.analyze_cyclone(

                event,

                latitude,

                longitude

            )

            analyses.append(analysis)

        result["track_analysis"] = analyses

        result["track_analysis_disclaimer"] = (

            "Distances are approximate regional geometry "
            "distances. Track lines may contain historical "
            "and forecast segments. Polygon dates and "
            "classes are provider metadata. Repaired "
            "geometries may differ from original provider "
            "boundaries. Intersection does not establish "
            "a confirmed local impact. Non-intersection "
            "does not guarantee safety. Only events "
            "selected by the centroid search filter "
            "are analyzed. Follow official IMD warnings."

        )

        return result


# Shared cyclone track analysis instance.

cyclone_track_analysis = CycloneTrackAnalysis()


# Test the complete cyclone track analysis service.

if __name__ == "__main__":

    print("=" * 70)
    print("DISASTERGUARD AI - CYCLONE TRACK ANALYSIS")
    print("=" * 70)

    result = cyclone_track_analysis.assess_location(

        latitude=8.0883,

        longitude=77.5385,

        forecast_days=7,

        search_radius_km=2000

    )

    print("\nLocation: Kanyakumari, Tamil Nadu")

    print("Coordinates:", result["location"])

    print("\nCYCLONE SUMMARY")

    print("-" * 70)

    for key, value in result["summary"].items():

        print(f"{key}: {value}")

    print("\nCYCLONE TRACK RESULTS")

    print("-" * 70)

    for event in result["track_analysis"]:

        print("\nCyclone:", event["name"])

        print("Status:", event["status"])

        print(
            "Centroid distance:",
            event.get("centroid_distance_km"),
            "km"
        )

        print("\nGEOMETRY SUMMARY")

        for key, value in event.get(
            "summary", {}
        ).items():

            print(f"{key}: {value}")

        print("\nClosest track record:")

        print(
            event.get("closest_track_record")
        )

        print("\nClosest wind polygon:")

        print(
            event.get("closest_wind_polygon")
        )

        print("\nWind polygon intersections:")

        intersections = event.get(
            "wind_intersections", []
        )

        if intersections:

            for record in intersections:

                print(record)

        else:

            print(
                "No intersections found "
                "in analyzed geometries."
            )

        print("\nGEOMETRY VALIDATION DETAILS")

        print("-" * 70)

        for category in [

            "track_analysis",

            "wind_analysis",

            "cone_analysis"

        ]:

            analysis = event.get(category, {})

            print("\nCategory:", category)

            print(
                "Analyzed:",
                analysis.get("records_analyzed")
            )

            print(
                "Repaired:",
                analysis.get("records_repaired")
            )

            print(
                "Skipped:",
                analysis.get("records_skipped")
            )

            for record in analysis.get(
                "skipped", []
            ):

                print(
                    "Skipped record:",
                    record
                )

    if not result["track_analysis"]:

        print(
            "No nearby cyclone geometries "
            "to analyze."
        )

    print("\nLOCAL WEATHER FORECAST")

    print("-" * 70)

    weather = result["local_weather_forecast"]

    for day in weather["daily_forecast"]:

        print(

            f"{day['date']} | "

            f"Rain: {day['rainfall_mm']} mm | "

            f"Wind: "
            f"{day['max_wind_speed_kmh']} km/h | "

            f"Gusts: "
            f"{day['max_wind_gusts_kmh']} km/h"

        )

    print("\nWEATHER SUMMARY")

    print("-" * 70)

    for key, value in weather["summary"].items():

        print(f"{key}: {value}")

    print("\nML MODEL STATUS")

    print("-" * 70)

    for key, value in result[
        "ml_prediction"
    ].items():

        print(f"{key}: {value}")

    print("\nGEOMETRY API ERRORS")

    print("-" * 70)

    print(result["geometry_errors"])

    print("\nDATA SOURCES")

    print("-" * 70)

    for source in result["data_sources"]:

        print(source)

    print("\nDISCLAIMER")

    print("-" * 70)

    print(result["disclaimer"])

    print(result["track_analysis_disclaimer"])

    print(
        "\nCYCLONE TRACK ANALYSIS COMPLETED!"
    )
