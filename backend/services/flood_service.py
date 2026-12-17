
import math
import requests

from datetime import datetime
from zoneinfo import ZoneInfo

from backend.utils.config import (
    FLOOD_API_URL,
    WEATHER_API_URL,
    API_TIMEOUT,
    TIMEZONE
)

from backend.services.weather_service import weather_service
from backend.services.model_loader import model_loader


class FloodService:

    def get_river_discharge(self, latitude, longitude):

        weather_service.validate_location(
            latitude, longitude
        )

        params = {
            "latitude": latitude,
            "longitude": longitude,
            "daily": "river_discharge",
            "past_days": 7,
            "forecast_days": 1
        }

        response = requests.get(
            FLOOD_API_URL,
            params=params,
            timeout=API_TIMEOUT
        )

        response.raise_for_status()

        data = response.json()

        if data.get("error"):
            raise RuntimeError(
                data.get("reason", "Flood API error")
            )

        return {
            "latitude": data["latitude"],
            "longitude": data["longitude"],
            "daily": data["daily"],
            "units": data["daily_units"],
            "source": "Open-Meteo Flood API"
        }

    def get_daily_precipitation(self, latitude, longitude):

        weather_service.validate_location(
            latitude, longitude
        )

        params = {
            "latitude": latitude,
            "longitude": longitude,
            "daily": "precipitation_sum",
            "past_days": 7,
            "forecast_days": 1,
            "timezone": TIMEZONE
        }

        data = weather_service.fetch_data(
            WEATHER_API_URL,
            params
        )

        return {
            "daily": data["daily"],
            "units": data["daily_units"],
            "timezone": data["timezone"],
            "source": "Open-Meteo Weather API"
        }

    def extract_features(self, latitude, longitude):

        weather_service.validate_location(
            latitude, longitude
        )

        rain_data = self.get_daily_precipitation(
            latitude, longitude
        )

        river_data = self.get_river_discharge(
            latitude, longitude
        )

        rainfall = dict(zip(
            rain_data["daily"]["time"],
            rain_data["daily"]["precipitation_sum"]
        ))

        discharge = dict(zip(
            river_data["daily"]["time"],
            river_data["daily"]["river_discharge"]
        ))

        today = datetime.now(
            ZoneInfo(TIMEZONE)
        ).date().isoformat()

        common_dates = sorted(
            set(rainfall.keys()) &
            set(discharge.keys())
        )

        # Exclude the incomplete current day
        valid_dates = [
            date for date in common_dates
            if date < today
        ]

        if not valid_dates:
            raise ValueError(
                "No matching completed dates found"
            )

        selected_date = valid_dates[-1]

        precipitation = rainfall[selected_date]
        river_discharge = discharge[selected_date]

        if precipitation is None or river_discharge is None:
            raise ValueError(
                "Missing environmental data"
            )

        if not all(
            math.isfinite(float(value)) and float(value) >= 0
            for value in [precipitation, river_discharge]
        ):
            raise ValueError(
                "Invalid environmental data"
            )

        features = {
            "precipitation_sum": float(precipitation),
            "river_discharge": float(river_discharge),
            "latitude": float(latitude),
            "longitude": float(longitude)
        }

        return {
            "data_date": selected_date,
            "features": features,
            "river_grid_location": {
                "latitude": river_data["latitude"],
                "longitude": river_data["longitude"]
            }
        }

    def predict_flood(self, latitude, longitude):

        extracted = self.extract_features(
            latitude, longitude
        )

        prediction = model_loader.predict(
            "flood",
            extracted["features"]
        )

        predicted_class = prediction["predicted_class"]

        labels = {
            0: "Non-flood proxy class",
            1: "Flood proxy class"
        }

        return {
            "disaster": "flood",

            "location": {
                "latitude": latitude,
                "longitude": longitude
            },

            "data_date": extracted["data_date"],

            "river_grid_location":
                extracted["river_grid_location"],

            "input_features": extracted["features"],

            "prediction": {
                "class": predicted_class,
                "label": labels[predicted_class],
                "model_score": prediction["model_score"],
                "class_scores": prediction["class_scores"]
            },

            "data_sources": [
                "Open-Meteo Weather API",
                "Open-Meteo Flood API"
            ],

            "model": "XGBoost",

            "disclaimer": (
                "Experimental flood classification using "
                "proxy labels and model-derived environmental "
                "data. Not an official flood warning or a "
                "calibrated flood probability."
            )
        }


# Shared flood service instance
flood_service = FloodService()
