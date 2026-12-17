
import math
import numpy as np
import pandas as pd

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from backend.utils.config import (
    HISTORICAL_WEATHER_API_URL,
    ELEVATION_API_URL,
    TIMEZONE
)

from backend.services.weather_service import weather_service
from backend.services.model_loader import model_loader

from models.landslide.landslide_preprocessing import (
    add_advanced_landslide_features
)


class LandslideService:

    BASE_FEATURES = [
        "rainfall_1d",
        "rainfall_3d",
        "rainfall_7d",
        "rainfall_15d",
        "rainfall_max_15d",
        "rainfall_avg_7d",
        "soil_moisture_1d",
        "soil_moisture_3d",
        "soil_moisture_7d",
        "soil_moisture_15d",
        "temperature_avg_7d",
        "elevation_m",
        "slope_degree",
        "elevation_std_m",
        "local_relief_m"
    ]

    LABELS = {
        0: "Background-like environmental conditions",
        1: "Landslide-associated environmental conditions"
    }

    # ==========================================
    # 1. Validate analysis date
    # ==========================================

    def validate_date(self, analysis_date):

        if analysis_date is None:
            raise ValueError(
                "An explicit historical analysis date is required."
            )

        analysis_date = datetime.strptime(
            analysis_date, "%Y-%m-%d"
        ).date()

        today = datetime.now(
            ZoneInfo(TIMEZONE)
        ).date()

        if analysis_date > today:
            raise ValueError(
                "Analysis date cannot be in the future."
            )

        return analysis_date

    # ==========================================
    # 2. Fetch historical weather
    # ==========================================

    def get_historical_weather(
        self,
        latitude,
        longitude,
        analysis_date
    ):

        weather_service.validate_location(
            latitude, longitude
        )

        analysis_date = self.validate_date(
            analysis_date
        )

        start_date = analysis_date - timedelta(days=15)
        end_date = analysis_date - timedelta(days=1)

        common_params = {
            "latitude": latitude,
            "longitude": longitude,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "timezone": TIMEZONE
        }

        # ERA5 rainfall and temperature

        rain_params = {
            **common_params,
            "daily": (
                "precipitation_sum,"
                "rain_sum,"
                "temperature_2m_mean"
            ),
            "models": "era5"
        }

        rain_data = weather_service.fetch_data(
            HISTORICAL_WEATHER_API_URL,
            rain_params
        )

        # ERA5-Land soil moisture

        soil_params = {
            **common_params,
            "hourly": "soil_moisture_0_to_7cm",
            "models": "era5_land"
        }

        soil_data = weather_service.fetch_data(
            HISTORICAL_WEATHER_API_URL,
            soil_params
        )

        daily = pd.DataFrame(rain_data["daily"])
        hourly = pd.DataFrame(soil_data["hourly"])

        daily["time"] = pd.to_datetime(daily["time"])
        hourly["time"] = pd.to_datetime(hourly["time"])

        daily = daily.sort_values("time").reset_index(
            drop=True
        )

        hourly = hourly.sort_values("time").reset_index(
            drop=True
        )

        # Validate exact observation window

        expected_daily = pd.date_range(
            start=start_date,
            periods=15,
            freq="D"
        )

        expected_hourly = pd.date_range(
            start=start_date,
            periods=360,
            freq="h"
        )

        if not pd.DatetimeIndex(
            daily["time"]
        ).equals(expected_daily):

            raise ValueError(
                "Incomplete or incorrect daily weather window."
            )

        if not pd.DatetimeIndex(
            hourly["time"]
        ).equals(expected_hourly):

            raise ValueError(
                "Incomplete or incorrect hourly soil moisture window."
            )

        if daily.isnull().any().any():
            raise ValueError(
                "Missing historical rainfall or temperature data."
            )

        if hourly.isnull().any().any():
            raise ValueError(
                "Missing historical soil moisture data."
            )

        daily_values = daily.drop(
            columns=["time"]
        ).to_numpy(dtype=float)

        hourly_values = hourly.drop(
            columns=["time"]
        ).to_numpy(dtype=float)

        if not np.isfinite(daily_values).all():
            raise ValueError("Invalid daily weather values.")

        if not np.isfinite(hourly_values).all():
            raise ValueError("Invalid soil moisture values.")

        return {
            "analysis_date": analysis_date.isoformat(),
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "daily": daily,
            "hourly": hourly
        }

    # ==========================================
    # 3. Extract weather features
    # ==========================================

    def extract_weather_features(
        self,
        latitude,
        longitude,
        analysis_date
    ):

        weather = self.get_historical_weather(
            latitude,
            longitude,
            analysis_date
        )

        daily = weather["daily"]
        hourly = weather["hourly"]

        # Match the original training calculations

        rain = daily["rain_sum"].astype(float)

        soil = hourly[
            "soil_moisture_0_to_7cm"
        ].astype(float)

        temp = daily[
            "temperature_2m_mean"
        ].astype(float)

        if (rain < 0).any():
            raise ValueError("Negative rainfall values.")

        if ((soil < 0) | (soil > 1)).any():
            raise ValueError("Invalid soil moisture range.")

        features = {
            "rainfall_1d": float(rain.iloc[-1]),

            "rainfall_3d": float(
                rain.tail(3).sum()
            ),

            "rainfall_7d": float(
                rain.tail(7).sum()
            ),

            "rainfall_15d": float(
                rain.sum()
            ),

            "rainfall_max_15d": float(
                rain.max()
            ),

            "rainfall_avg_7d": float(
                rain.tail(7).mean()
            ),

            "soil_moisture_1d": float(
                soil.tail(24).mean()
            ),

            "soil_moisture_3d": float(
                soil.tail(72).mean()
            ),

            "soil_moisture_7d": float(
                soil.tail(168).mean()
            ),

            "soil_moisture_15d": float(
                soil.mean()
            ),

            "temperature_avg_7d": float(
                temp.tail(7).mean()
            )
        }

        return {
            "analysis_date": weather["analysis_date"],
            "start_date": weather["start_date"],
            "end_date": weather["end_date"],
            "features": features
        }

    # ==========================================
    # 4. Extract terrain features
    # ==========================================

    def get_terrain_features(
        self,
        latitude,
        longitude
    ):

        weather_service.validate_location(
            latitude, longitude
        )

        radius_km = 1.0

        lat_offset = radius_km / 111.32

        cos_lat = math.cos(
            math.radians(latitude)
        )

        if abs(cos_lat) < 1e-6:
            raise ValueError(
                "Terrain sampling unavailable near the poles."
            )

        lon_offset = radius_km / (
            111.32 * cos_lat
        )

        # Center, north, south, east and west

        latitudes = [
            latitude,
            latitude + lat_offset,
            latitude - lat_offset,
            latitude,
            latitude
        ]

        longitudes = [
            longitude,
            longitude,
            longitude,
            longitude + lon_offset,
            longitude - lon_offset
        ]

        for lat, lon in zip(latitudes, longitudes):
            weather_service.validate_location(lat, lon)

        params = {
            "latitude": ",".join(
                map(str, latitudes)
            ),
            "longitude": ",".join(
                map(str, longitudes)
            )
        }

        data = weather_service.fetch_data(
            ELEVATION_API_URL,
            params
        )

        elevations = np.asarray(
            data["elevation"],
            dtype=float
        )

        if elevations.shape != (5,):
            raise ValueError(
                "Expected five elevation observations."
            )

        if not np.isfinite(elevations).all():
            raise ValueError(
                "Missing or invalid elevation data."
            )

        center, north, south, east, west = elevations

        distance_m = radius_km * 1000

        dz_dx = (east - west) / (
            2 * distance_m
        )

        dz_dy = (north - south) / (
            2 * distance_m
        )

        slope_degree = math.degrees(
            math.atan(
                math.sqrt(
                    dz_dx ** 2 + dz_dy ** 2
                )
            )
        )

        return {
            "elevation_m": float(center),

            "slope_degree": float(
                slope_degree
            ),

            "elevation_std_m": float(
                np.std(elevations)
            ),

            "local_relief_m": float(
                np.max(elevations)
                - np.min(elevations)
            )
        }

    # ==========================================
    # 5. Generate all 22 model features
    # ==========================================

    def extract_features(
        self,
        latitude,
        longitude,
        analysis_date
    ):

        weather = self.extract_weather_features(
            latitude,
            longitude,
            analysis_date
        )

        terrain = self.get_terrain_features(
            latitude,
            longitude
        )

        base_features = {
            **weather["features"],
            **terrain
        }

        feature_df = pd.DataFrame(
            [base_features],
            columns=self.BASE_FEATURES
        )

        # Reuse the saved training preprocessing

        feature_df = add_advanced_landslide_features(
            feature_df
        )

        required_features = model_loader.get_features(
            "landslide"
        )

        missing_features = [
            feature
            for feature in required_features
            if feature not in feature_df.columns
        ]

        if missing_features:
            raise ValueError(
                f"Missing model features: {missing_features}"
            )

        feature_df = feature_df[required_features]

        if not np.isfinite(
            feature_df.to_numpy(dtype=float)
        ).all():

            raise ValueError(
                "Invalid values in landslide model features."
            )

        features = {
            key: float(value)
            for key, value in feature_df.iloc[0].items()
        }

        return {
            "analysis_date": weather["analysis_date"],
            "weather_start_date": weather["start_date"],
            "weather_end_date": weather["end_date"],
            "feature_count": len(features),
            "features": features
        }

    # ==========================================
    # 6. Run landslide model
    # ==========================================

    def predict_landslide(
        self,
        latitude,
        longitude,
        analysis_date
    ):

        extracted = self.extract_features(
            latitude,
            longitude,
            analysis_date
        )

        prediction = model_loader.predict(
            "landslide",
            extracted["features"]
        )

        predicted_class = prediction[
            "predicted_class"
        ]

        return {
            "disaster": "landslide",

            "location": {
                "latitude": latitude,
                "longitude": longitude
            },

            "analysis_date": extracted[
                "analysis_date"
            ],

            "weather_window": {
                "start_date": extracted[
                    "weather_start_date"
                ],
                "end_date": extracted[
                    "weather_end_date"
                ]
            },

            "feature_count": extracted[
                "feature_count"
            ],

            "input_features": extracted[
                "features"
            ],

            "prediction": {
                "class": predicted_class,

                "label": self.LABELS[
                    predicted_class
                ],

                "model_score": prediction[
                    "model_score"
                ],

                "class_scores": prediction[
                    "class_scores"
                ]
            },

            "data_sources": [
                "Open-Meteo ERA5 Historical Weather",
                "Open-Meteo ERA5-Land Soil Moisture",
                "Open-Meteo Elevation API"
            ],

            "model": "XGBoost",

            "live_data": False,

            "disclaimer": (
                "Experimental historical environmental "
                "classification using recorded landslides "
                "and background proxy samples. Model scores "
                "are not calibrated landslide probabilities. "
                "This is not an official landslide warning."
            )
        }


# Shared service instance

landslide_service = LandslideService()
