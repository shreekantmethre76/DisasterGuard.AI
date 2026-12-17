
import math

from datetime import datetime, timezone

from backend.services.model_loader import (
    model_loader
)

from backend.services.earthquake_service import (
    earthquake_service
)


class EarthquakeRegionalService:

    def calculate_distance(
        self,
        lat1,
        lon1,
        lat2,
        lon2
    ):

        earth_radius = 6371.0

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

        return earth_radius * 2 * math.asin(
            math.sqrt(a)
        )

    def get_magnitude_distribution(self, events):

        distribution = {
            "below_4": 0,
            "4_to_below_5": 0,
            "5_to_below_6": 0,
            "6_and_above": 0
        }

        for event in events:

            magnitude = event["magnitude"]

            if magnitude < 4:

                distribution["below_4"] += 1

            elif magnitude < 5:

                distribution["4_to_below_5"] += 1

            elif magnitude < 6:

                distribution["5_to_below_6"] += 1

            else:

                distribution["6_and_above"] += 1

        return distribution

    def assess_location(
        self,
        latitude,
        longitude,
        radius_km=500,
        past_days=30,
        min_magnitude=2.5,
        limit=100
    ):

        if not -90 <= latitude <= 90:
            raise ValueError("Invalid latitude.")

        if not -180 <= longitude <= 180:
            raise ValueError("Invalid longitude.")

        if not 0 < radius_km <= 2000:
            raise ValueError("Invalid search radius.")

        if not 1 <= past_days <= 90:
            raise ValueError("Invalid past days.")

        if not 0 <= min_magnitude <= 10:
            raise ValueError("Invalid minimum magnitude.")

        if not 1 <= limit <= 100:
            raise ValueError("Invalid event limit.")

        # Retrieve recent recorded earthquakes.

        data = earthquake_service.get_recent_earthquakes(
            latitude=latitude,
            longitude=longitude,
            radius_km=radius_km,
            past_days=past_days,
            min_magnitude=min_magnitude,
            limit=limit
        )

        events = []

        skipped_events = []

        # Analyze each recorded earthquake.

        for event in data["earthquakes"]:

            try:

                magnitude = float(
                    event["magnitude"]
                )

                depth = float(
                    event["depth_km"]
                )

                event_lat = float(
                    event["latitude"]
                )

                event_lon = float(
                    event["longitude"]
                )

                values = [
                    magnitude,
                    depth,
                    event_lat,
                    event_lon
                ]

                if not all(
                    math.isfinite(value)
                    for value in values
                ):

                    raise ValueError(
                        "Invalid earthquake values."
                    )

                distance = self.calculate_distance(
                    latitude,
                    longitude,
                    event_lat,
                    event_lon
                )

                events.append({

                    **event,

                    "magnitude": magnitude,

                    "depth_km": depth,

                    "distance_km": round(
                        distance, 2
                    )

                })

            except (
                ValueError,
                TypeError,
                KeyError
            ) as error:

                skipped_events.append({

                    "event_id":
                        event.get("event_id"),

                    "error": str(error)

                })

        # Sort earthquakes by distance.

        events.sort(
            key=lambda event:
                event["distance_km"]
        )

        nearest_event = (
            events[0]
            if events
            else None
        )

        strongest_event = max(
            events,
            key=lambda event:
                event["magnitude"],
            default=None
        )

        latest_event = max(
            events,
            key=lambda event:
                event["event_time"],
            default=None
        )

        # Regional magnitude distribution.

        distribution = (
            self.get_magnitude_distribution(
                events
            )
        )

        # Count earthquakes within 100 km.

        nearby_events = [

            event

            for event in events

            if event["distance_km"] <= 100

        ]

        # Count recorded earthquakes of M5 or above.

        magnitude_5_plus = [

            event

            for event in events

            if event["magnitude"] >= 5

        ]

        average_magnitude = (

            round(
                sum(
                    event["magnitude"]
                    for event in events
                ) / len(events),
                2
            )

            if events

            else None

        )

        average_depth = (

            round(
                sum(
                    event["depth_km"]
                    for event in events
                ) / len(events),
                2
            )

            if events

            else None

        )

        # Apply existing XGBoost model to recorded
        # earthquakes, not future earthquake events.

        ml_results = []

        ml_errors = []

        for event in events:

            try:

                prediction = (
                    earthquake_service.predict_earthquake(
                        event
                    )
                )

                ml_results.append(prediction)

            except Exception as error:

                ml_errors.append({

                    "event_id":
                        event.get("event_id"),

                    "error": str(error)

                })

        correct_predictions = sum(

            1

            for result in ml_results

            if result.get(
                "correct_classification"
            ) is True

        )

        evaluated_predictions = sum(

            1

            for result in ml_results

            if result.get(
                "correct_classification"
            ) is not None

        )

        sample_accuracy = (

            correct_predictions
            / evaluated_predictions

            if evaluated_predictions

            else None

        )

        if events:

            assessment = (
                "Recent recorded seismic activity "
                "found within the selected region."
            )

        else:

            assessment = (
                "No usable earthquake records found "
                "for the selected search parameters."
            )

        return {

            "disaster": "earthquake",

            "location": {

                "latitude": latitude,

                "longitude": longitude

            },

            "fetched_at": datetime.now(
                timezone.utc
            ).isoformat(),

            "search_parameters": {

                "radius_km": radius_km,

                "past_days": past_days,

                "minimum_magnitude": min_magnitude,

                "event_limit": limit

            },

            "summary": {

                "events_returned":
                    len(data["earthquakes"]),

                "events_analyzed":
                    len(events),

                "events_skipped":
                    len(skipped_events),

                "event_limit_reached":
                    len(data["earthquakes"]) >= limit,

                "events_within_100_km":
                    len(nearby_events),

                "events_magnitude_5_plus":
                    len(magnitude_5_plus),

                "average_magnitude":
                    average_magnitude,

                "average_depth_km":
                    average_depth,

                "maximum_magnitude": (

                    strongest_event["magnitude"]

                    if strongest_event

                    else None

                ),

                "nearest_distance_km": (

                    nearest_event["distance_km"]

                    if nearest_event

                    else None

                ),

                "overall_assessment":
                    assessment

            },

            "magnitude_distribution":
                distribution,

            "nearest_earthquake":
                nearest_event,

            "strongest_earthquake":
                strongest_event,

            "latest_earthquake":
                latest_event,

            "earthquakes":
                events,

            "skipped_events":
                skipped_events,

            "ml_analysis": {

                "model": "XGBoost",

                "analysis_type":
                    "Recorded-event classification",

                "predictions_generated":
                    len(ml_results),

                "predictions_evaluated":
                    evaluated_predictions,

                "correct_classifications":
                    correct_predictions,

                "sample_accuracy":
                    sample_accuracy,

                "future_prediction_available":
                    False,

                "predictions":
                    ml_results,

                "errors":
                    ml_errors

            },

            "data_sources": [

                "USGS Earthquake API"

            ],

            "disclaimer": (

                "This assessment describes recent "
                "recorded earthquakes within the "
                "selected search parameters. "
                "Returned records may be limited "
                "by the event limit and catalog "
                "completeness. Distances are "
                "surface distances, not distances "
                "to underground earthquake sources. "
                "The XGBoost model classifies recorded "
                "events and cannot predict future "
                "earthquake timing, location or "
                "magnitude. Sample accuracy is not "
                "independent model validation. "
                "Absence of recent earthquakes does "
                "not establish safety. This is not "
                "an official earthquake warning."

            )

        }


earthquake_regional_service = (
    EarthquakeRegionalService()
)


if __name__ == "__main__":

    model_loader.load_all_models()

    print("=" * 70)

    print(
        "DISASTERGUARD AI - REGIONAL EARTHQUAKE ASSESSMENT"
    )

    print("=" * 70)

    result = (
        earthquake_regional_service.assess_location(

            latitude=30.3165,

            longitude=78.0322,

            radius_km=1000,

            past_days=30,

            min_magnitude=2.5,

            limit=100

        )
    )

    print("\nLocation: Dehradun, Uttarakhand")

    print("Coordinates:", result["location"])

    print("\nSEARCH PARAMETERS")

    print("-" * 70)

    for key, value in result[
        "search_parameters"
    ].items():

        print(f"{key}: {value}")

    print("\nREGIONAL EARTHQUAKE SUMMARY")

    print("-" * 70)

    for key, value in result[
        "summary"
    ].items():

        print(f"{key}: {value}")

    print("\nMAGNITUDE DISTRIBUTION")

    print("-" * 70)

    for key, value in result[
        "magnitude_distribution"
    ].items():

        print(f"{key}: {value}")

    print("\nNEAREST EARTHQUAKE")

    print("-" * 70)

    print(result["nearest_earthquake"])

    print("\nSTRONGEST EARTHQUAKE")

    print("-" * 70)

    print(result["strongest_earthquake"])

    print("\nLATEST EARTHQUAKE")

    print("-" * 70)

    print(result["latest_earthquake"])

    print("\nTEN NEAREST EARTHQUAKES")

    print("-" * 70)

    for event in result["earthquakes"][:10]:

        print(

            f"{event['event_time']} | "

            f"Magnitude: {event['magnitude']} | "

            f"Depth: {event['depth_km']} km | "

            f"Distance: {event['distance_km']} km | "

            f"{event['place']}"

        )

    print("\nML CLASSIFICATION SUMMARY")

    print("-" * 70)

    ml = result["ml_analysis"]

    for key in [

        "model",

        "analysis_type",

        "predictions_generated",

        "predictions_evaluated",

        "correct_classifications",

        "sample_accuracy",

        "future_prediction_available"

    ]:

        print(f"{key}: {ml[key]}")

    print("\nML errors:", ml["errors"])

    print(
        "\nSkipped events:",
        result["skipped_events"]
    )

    print("\nDISCLAIMER")

    print("-" * 70)

    print(result["disclaimer"])

    print(
        "\nREGIONAL EARTHQUAKE ASSESSMENT COMPLETED!"
    )
