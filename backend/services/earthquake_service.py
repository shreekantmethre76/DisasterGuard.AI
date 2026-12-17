
import math
import requests

from datetime import datetime, timedelta, timezone

from backend.utils.config import (
    EARTHQUAKE_API_URL,
    API_TIMEOUT
)

from backend.services.weather_service import weather_service
from backend.services.model_loader import model_loader


class EarthquakeService:

    MAGNITUDE_LABELS = {
        0: "Magnitude below 4.0",
        1: "Magnitude 4.0 to below 5.0",
        2: "Magnitude 5.0 to below 6.0",
        3: "Magnitude 6.0 and above"
    }

    def get_recent_earthquakes(
        self,
        latitude,
        longitude,
        radius_km=500,
        past_days=30,
        min_magnitude=2.5,
        limit=20
    ):

        weather_service.validate_location(
            latitude, longitude
        )

        end_time = datetime.now(timezone.utc)

        start_time = end_time - timedelta(
            days=past_days
        )

        params = {
            "format": "geojson",
            "starttime": start_time.isoformat(),
            "endtime": end_time.isoformat(),
            "latitude": latitude,
            "longitude": longitude,
            "maxradiuskm": radius_km,
            "minmagnitude": min_magnitude,
            "eventtype": "earthquake",
            "orderby": "time",
            "limit": limit
        }

        response = requests.get(
            EARTHQUAKE_API_URL,
            params=params,
            timeout=API_TIMEOUT
        )

        response.raise_for_status()

        data = response.json()

        earthquakes = []

        for event in data.get("features", []):

            properties = event["properties"]
            coordinates = event["geometry"]["coordinates"]

            event_time = datetime.fromtimestamp(
                properties["time"] / 1000,
                tz=timezone.utc
            )

            earthquake = {
                "event_id": event["id"],
                "place": properties.get("place"),
                "magnitude": properties.get("mag"),
                "latitude": coordinates[1],
                "longitude": coordinates[0],
                "depth_km": coordinates[2],
                "event_time": event_time.isoformat(),
                "year": event_time.year,
                "month": event_time.month,
                "hour": event_time.hour,
                "status": properties.get("status"),
                "url": properties.get("url")
            }

            earthquakes.append(earthquake)

        return {
            "source": "USGS Earthquake API",

            "search_location": {
                "latitude": latitude,
                "longitude": longitude
            },

            "radius_km": radius_km,
            "past_days": past_days,
            "minimum_magnitude": min_magnitude,
            "event_count": len(earthquakes),
            "earthquakes": earthquakes
        }

    def get_magnitude_class(self, magnitude):

        if magnitude is None:
            return None

        magnitude = float(magnitude)

        if not math.isfinite(magnitude):
            return None

        if magnitude < 4.0:
            return 0

        elif magnitude < 5.0:
            return 1

        elif magnitude < 6.0:
            return 2

        return 3

    def extract_features(self, event):

        required_features = model_loader.get_features(
            "earthquake"
        )

        features = {}

        for feature in required_features:

            if feature not in event:
                raise ValueError(
                    f"Missing feature: {feature}"
                )

            value = event[feature]

            if value is None:
                raise ValueError(
                    f"Missing value: {feature}"
                )

            value = float(value)

            if not math.isfinite(value):
                raise ValueError(
                    f"Invalid value: {feature}"
                )

            features[feature] = value

        weather_service.validate_location(
            features["latitude"],
            features["longitude"]
        )

        return features

    def predict_earthquake(self, event):

        features = self.extract_features(event)

        prediction = model_loader.predict(
            "earthquake",
            features
        )

        predicted_class = prediction["predicted_class"]

        actual_class = self.get_magnitude_class(
            event.get("magnitude")
        )

        return {
            "event_id": event["event_id"],
            "place": event.get("place"),
            "event_time": event["event_time"],

            "location": {
                "latitude": event["latitude"],
                "longitude": event["longitude"],
                "depth_km": event["depth_km"]
            },

            "input_features": features,

            "observed": {
                "magnitude": event.get("magnitude"),
                "class": actual_class,
                "label": self.MAGNITUDE_LABELS.get(
                    actual_class
                ),
                "status": event.get("status"),
                "source": "USGS"
            },

            "prediction": {
                "class": predicted_class,
                "label": self.MAGNITUDE_LABELS[
                    predicted_class
                ],
                "model_score": prediction["model_score"],
                "class_scores": prediction["class_scores"]
            },

            "correct_classification": (
                predicted_class == actual_class
                if actual_class is not None
                else None
            ),

            "event_url": event.get("url"),

            "model": "XGBoost",

            "disclaimer": (
                "Experimental magnitude classification "
                "of an already recorded earthquake. "
                "Not a future earthquake prediction "
                "or an earthquake early warning."
            )
        }

    def analyze_recent_earthquakes(
        self,
        latitude,
        longitude,
        radius_km=500,
        past_days=30,
        min_magnitude=2.5,
        limit=20
    ):

        data = self.get_recent_earthquakes(
            latitude=latitude,
            longitude=longitude,
            radius_km=radius_km,
            past_days=past_days,
            min_magnitude=min_magnitude,
            limit=limit
        )

        results = []
        skipped_events = []

        for event in data["earthquakes"]:

            try:
                result = self.predict_earthquake(event)
                results.append(result)

            except (ValueError, TypeError, KeyError) as error:

                skipped_events.append({
                    "event_id": event.get("event_id"),
                    "reason": str(error)
                })

        evaluated = [
            result for result in results
            if result["correct_classification"] is not None
        ]

        correct = sum(
            result["correct_classification"]
            for result in evaluated
        )

        sample_accuracy = (
            correct / len(evaluated)
            if evaluated
            else None
        )

        return {
            "disaster": "earthquake",
            "source": data["source"],
            "search_location": data["search_location"],
            "radius_km": radius_km,
            "past_days": past_days,

            "summary": {
                "events_found": data["event_count"],
                "events_analyzed": len(results),
                "events_skipped": len(skipped_events),
                "events_evaluated": len(evaluated),
                "correct_classifications": correct,
                "sample_accuracy": sample_accuracy
            },

            "earthquakes": results,
            "skipped_events": skipped_events,

            "disclaimer": (
                "Sample accuracy describes only the "
                "retrieved events. It is not a validated "
                "generalization accuracy or a measure "
                "of future earthquake prediction ability."
            )
        }


# Shared earthquake service instance
earthquake_service = EarthquakeService()
