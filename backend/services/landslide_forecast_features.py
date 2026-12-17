
import numpy as np
import pandas as pd

from backend.services.landslide_forecast_service import (
    landslide_forecast_service
)

from backend.services.landslide_service import (
    landslide_service
)

from backend.services.model_loader import (
    model_loader
)

from models.landslide.landslide_preprocessing import (
    add_advanced_landslide_features
)


class LandslideForecastFeatures:

    def prepare_weather(self, weather):

        daily = pd.DataFrame(weather["daily"])
        hourly = pd.DataFrame(weather["hourly"])

        daily["time"] = pd.to_datetime(
            daily["time"]
        )

        hourly["time"] = pd.to_datetime(
            hourly["time"]
        )

        daily = daily.sort_values("time")
        hourly = hourly.sort_values("time")

        soil_columns = [
            "soil_moisture_0_to_1cm",
            "soil_moisture_1_to_3cm",
            "soil_moisture_3_to_9cm"
        ]

        soil_values = hourly[soil_columns].to_numpy(
            dtype=float
        )

        if not np.isfinite(soil_values).all():
            raise ValueError(
                "Invalid soil moisture values."
            )

        if (
            (soil_values < 0).any()
            or (soil_values > 1).any()
        ):
            raise ValueError(
                "Soil moisture outside valid range."
            )

        # Approximate 0-7 cm soil moisture.
        # This is not equivalent to ERA5-Land.

        hourly["estimated_soil_moisture"] = (
            hourly["soil_moisture_0_to_1cm"]
            + 2 * hourly["soil_moisture_1_to_3cm"]
            + 4 * hourly["soil_moisture_3_to_9cm"]
        ) / 7

        return daily, hourly

    def extract_rolling_features(
        self,
        daily,
        hourly,
        assessment_date
    ):

        assessment_date = pd.Timestamp(
            assessment_date
        )

        start_date = (
            assessment_date - pd.Timedelta(days=15)
        )

        daily_window = daily[
            (daily["time"] >= start_date)
            & (daily["time"] < assessment_date)
        ]

        hourly_window = hourly[
            (hourly["time"] >= start_date)
            & (hourly["time"] < assessment_date)
        ]

        if len(daily_window) != 15:
            raise ValueError(
                "Expected 15 daily weather records."
            )

        if len(hourly_window) != 360:
            raise ValueError(
                "Expected 360 hourly weather records."
            )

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

        if not np.array_equal(
            daily_window["time"].to_numpy(),
            expected_daily.to_numpy()
        ):
            raise ValueError(
                "Missing or duplicate daily timestamps."
            )

        if not np.array_equal(
            hourly_window["time"].to_numpy(),
            expected_hourly.to_numpy()
        ):
            raise ValueError(
                "Missing or duplicate hourly timestamps."
            )

        rainfall = daily_window[
            "rain_sum"
        ].to_numpy(dtype=float)

        temperature = daily_window[
            "temperature_2m_mean"
        ].to_numpy(dtype=float)

        soil = hourly_window[
            "estimated_soil_moisture"
        ].to_numpy(dtype=float)

        if not all(
            np.isfinite(values).all()
            for values in [rainfall, temperature, soil]
        ):
            raise ValueError(
                "Missing or invalid weather values."
            )

        if (rainfall < 0).any():
            raise ValueError("Invalid rainfall values.")

        features = {
            "rainfall_1d": float(
                rainfall[-1]
            ),

            "rainfall_3d": float(
                rainfall[-3:].sum()
            ),

            "rainfall_7d": float(
                rainfall[-7:].sum()
            ),

            "rainfall_15d": float(
                rainfall.sum()
            ),

            "rainfall_max_15d": float(
                rainfall.max()
            ),

            "rainfall_avg_7d": float(
                rainfall[-7:].mean()
            ),

            "soil_moisture_1d": float(
                soil[-24:].mean()
            ),

            "soil_moisture_3d": float(
                soil[-72:].mean()
            ),

            "soil_moisture_7d": float(
                soil[-168:].mean()
            ),

            "soil_moisture_15d": float(
                soil.mean()
            ),

            "temperature_avg_7d": float(
                temperature[-7:].mean()
            )
        }

        return {
            "assessment_date":
                assessment_date.strftime("%Y-%m-%d"),

            "weather_start_date":
                start_date.strftime("%Y-%m-%d"),

            "weather_end_date": (
                assessment_date - pd.Timedelta(days=1)
            ).strftime("%Y-%m-%d"),

            "features": features
        }

    def get_forecast_features(
        self,
        latitude,
        longitude,
        forecast_days=7
    ):

        weather = (
            landslide_forecast_service.get_combined_weather(
                latitude=latitude,
                longitude=longitude,
                forecast_days=forecast_days
            )
        )

        daily, hourly = self.prepare_weather(
            weather
        )

        # Reuse our existing terrain extraction.

        terrain = landslide_service.get_terrain_features(
            latitude,
            longitude
        )

        required_features = model_loader.get_features(
            "landslide"
        )

        assessment_dates = daily[
            "time"
        ].iloc[-forecast_days:]

        forecast_records = []

        for assessment_date in assessment_dates:

            rolling = self.extract_rolling_features(
                daily,
                hourly,
                assessment_date
            )

            base_features = {
                **rolling["features"],
                **terrain
            }

            feature_df = pd.DataFrame(
                [base_features]
            )

            feature_df = (
                add_advanced_landslide_features(
                    feature_df
                )
            )

            missing_features = [
                feature
                for feature in required_features
                if feature not in feature_df.columns
            ]

            if missing_features:
                raise ValueError(
                    f"Missing features: {missing_features}"
                )

            ordered = feature_df[
                required_features
            ].iloc[0]

            if not np.isfinite(
                ordered.to_numpy(dtype=float)
            ).all():
                raise ValueError(
                    "Invalid model feature values."
                )

            features = {
                key: float(value)
                for key, value in ordered.items()
            }

            forecast_records.append({
                "assessment_date":
                    rolling["assessment_date"],

                "weather_start_date":
                    rolling["weather_start_date"],

                "weather_end_date":
                    rolling["weather_end_date"],

                "feature_count": len(features),

                "features": features
            })

        return {
            "location": {
                "latitude": latitude,
                "longitude": longitude
            },

            "forecast_days": forecast_days,

            "terrain_features": terrain,

            "daily_features": forecast_records,

            "soil_moisture_method": (
                "Approximate depth-weighted forecast "
                "soil moisture"
            ),

            "source_compatibility_validated": False,

            "experimental": True,

            "source": weather["source"]
        }


landslide_forecast_features = (
    LandslideForecastFeatures()
)


if __name__ == "__main__":

    model_loader.load_all_models()

    result = (
        landslide_forecast_features.get_forecast_features(
            latitude=11.4102,
            longitude=76.6950,
            forecast_days=7
        )
    )

    print("=" * 65)
    print("LANDSLIDE FORECAST FEATURE EXTRACTION")
    print("=" * 65)

    print("\nLocation: Ooty, Tamil Nadu")

    print("\nTERRAIN FEATURES")
    print("-" * 65)

    for key, value in result["terrain_features"].items():
        print(f"{key}: {value}")

    print("\nROLLING FORECAST FEATURES")
    print("-" * 65)

    for day in result["daily_features"]:

        features = day["features"]

        print("\nAssessment date:", day["assessment_date"])

        print(
            "Weather window:",
            day["weather_start_date"],
            "to",
            day["weather_end_date"]
        )

        print("Feature count:", day["feature_count"])

        print(
            "Rainfall 1d:",
            round(features["rainfall_1d"], 4)
        )

        print(
            "Rainfall 3d:",
            round(features["rainfall_3d"], 4)
        )

        print(
            "Rainfall 7d:",
            round(features["rainfall_7d"], 4)
        )

        print(
            "Rainfall 15d:",
            round(features["rainfall_15d"], 4)
        )

        print(
            "Soil moisture 7d:",
            round(features["soil_moisture_7d"], 4)
        )

    print("\nFIRST ASSESSMENT - ALL 22 FEATURES")
    print("-" * 65)

    for key, value in result[
        "daily_features"
    ][0]["features"].items():

        print(f"{key}: {value:.6f}")

    assert len(result["daily_features"]) == 7

    assert all(
        day["feature_count"] == 22
        for day in result["daily_features"]
    )

    print("\nTotal assessment dates: 7")
    print("Features per assessment: 22")

    print("\nLANDSLIDE FORECAST FEATURES WORKING!")
