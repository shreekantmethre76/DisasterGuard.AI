
import math
import requests

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from backend.utils.config import (
    WEATHER_API_URL,
    API_TIMEOUT,
    TIMEZONE
)


class ForecastService:

    def validate_location(self, latitude, longitude):

        if not -90 <= latitude <= 90:
            raise ValueError("Invalid latitude.")

        if not -180 <= longitude <= 180:
            raise ValueError("Invalid longitude.")

    def get_weather_forecast(
        self,
        latitude,
        longitude,
        forecast_days=7
    ):

        self.validate_location(latitude, longitude)

        if not 1 <= forecast_days <= 7:
            raise ValueError(
                "Forecast days must be between 1 and 7."
            )

        params = {
            "latitude": latitude,
            "longitude": longitude,

            "current": (
                "temperature_2m,"
                "relative_humidity_2m,"
                "precipitation,"
                "rain,"
                "surface_pressure,"
                "wind_speed_10m,"
                "wind_gusts_10m,"
                "weather_code"
            ),

            "hourly": (
                "temperature_2m,"
                "relative_humidity_2m,"
                "precipitation,"
                "rain,"
                "surface_pressure,"
                "wind_speed_10m,"
                "wind_gusts_10m,"
                "soil_moisture_0_to_1cm,"
                "soil_moisture_1_to_3cm,"
                "soil_moisture_3_to_9cm"
            ),

            "daily": (
                "weather_code,"
                "temperature_2m_max,"
                "temperature_2m_min,"
                "temperature_2m_mean,"
                "precipitation_sum,"
                "rain_sum,"
                "precipitation_probability_max,"
                "wind_speed_10m_max,"
                "wind_gusts_10m_max"
            ),

            "forecast_days": forecast_days,
            "timezone": TIMEZONE,
            "wind_speed_unit": "kmh"
        }

        response = requests.get(
            WEATHER_API_URL,
            params=params,
            timeout=API_TIMEOUT
        )

        response.raise_for_status()

        data = response.json()

        if not all(
            key in data
            for key in ["current", "hourly", "daily"]
        ):
            raise ValueError(
                "Incomplete weather forecast response."
            )

        return {
            "location": {
                "latitude": latitude,
                "longitude": longitude
            },

            "weather_grid_location": {
                "latitude": data.get("latitude"),
                "longitude": data.get("longitude")
            },

            "elevation_m": data.get("elevation"),
            "timezone": data.get("timezone"),
            "forecast_days": forecast_days,

            "fetched_at": datetime.now(
                ZoneInfo(TIMEZONE)
            ).isoformat(),

            "current_weather": data["current"],
            "hourly_forecast": data["hourly"],
            "daily_forecast": data["daily"],

            "units": {
                "current": data.get("current_units"),
                "hourly": data.get("hourly_units"),
                "daily": data.get("daily_units")
            },

            "source": "Open-Meteo Weather Forecast API"
        }

    def get_forecast_summary(
        self,
        latitude,
        longitude,
        forecast_days=7
    ):

        forecast = self.get_weather_forecast(
            latitude,
            longitude,
            forecast_days
        )

        daily = forecast["daily_forecast"]

        required_fields = [
            "rain_sum",
            "precipitation_sum",
            "temperature_2m_max",
            "temperature_2m_min",
            "wind_speed_10m_max",
            "wind_gusts_10m_max",
            "precipitation_probability_max"
        ]

        dates = daily["time"]

        if len(dates) != forecast_days:
            raise ValueError(
                "Unexpected number of forecast dates."
            )

        for field in required_fields:

            values = daily.get(field, [])

            if len(values) != len(dates):
                raise ValueError(
                    f"Incomplete forecast field: {field}"
                )

            if any(
                value is None
                or not math.isfinite(float(value))
                for value in values
            ):
                raise ValueError(
                    f"Missing or invalid values: {field}"
                )

        daily_records = []

        for index, date in enumerate(dates):

            daily_records.append({
                "date": date,

                "rainfall_mm":
                    daily["rain_sum"][index],

                "precipitation_mm":
                    daily["precipitation_sum"][index],

                "max_temperature_c":
                    daily["temperature_2m_max"][index],

                "min_temperature_c":
                    daily["temperature_2m_min"][index],

                "max_wind_speed_kmh":
                    daily["wind_speed_10m_max"][index],

                "max_wind_gusts_kmh":
                    daily["wind_gusts_10m_max"][index],

                "max_precipitation_probability":
                    daily["precipitation_probability_max"][index]
            })

        rainfall = daily["rain_sum"]

        peak_rainfall_index = rainfall.index(
            max(rainfall)
        )

        summary = {
            "total_rainfall_mm": round(
                sum(rainfall), 2
            ),

            "total_precipitation_mm": round(
                sum(daily["precipitation_sum"]), 2
            ),

            "maximum_daily_rainfall_mm": max(
                rainfall
            ),

            "peak_rainfall_date":
                dates[peak_rainfall_index],

            "maximum_wind_speed_kmh": max(
                daily["wind_speed_10m_max"]
            ),

            "maximum_wind_gusts_kmh": max(
                daily["wind_gusts_10m_max"]
            ),

            "maximum_temperature_c": max(
                daily["temperature_2m_max"]
            ),

            "minimum_temperature_c": min(
                daily["temperature_2m_min"]
            ),

            "maximum_precipitation_probability": max(
                daily["precipitation_probability_max"]
            )
        }

        return {
            "location": forecast["location"],
            "weather_grid_location":
                forecast["weather_grid_location"],

            "elevation_m": forecast["elevation_m"],
            "forecast_days": forecast_days,
            "fetched_at": forecast["fetched_at"],

            "forecast_start_date": dates[0],
            "forecast_end_date": dates[-1],

            "current_weather":
                forecast["current_weather"],

            "summary": summary,
            "daily_forecast": daily_records,

            "source": forecast["source"],

            "disclaimer": (
                "Weather forecasts may change. "
                "This is not an official disaster warning."
            )
        }


forecast_service = ForecastService()


if __name__ == "__main__":

    result = forecast_service.get_forecast_summary(
        latitude=12.9716,
        longitude=77.5946,
        forecast_days=7
    )

    print("=" * 65)
    print("DISASTERGUARD AI - WEATHER FORECAST")
    print("=" * 65)

    print("\nLocation: Bengaluru")
    print("Coordinates:", result["location"])
    print("Elevation:", result["elevation_m"], "m")
    print("Fetched at:", result["fetched_at"])

    print("\nCURRENT WEATHER")
    print("-" * 65)

    for key, value in result["current_weather"].items():
        print(f"{key}: {value}")

    print("\n7-DAY WEATHER FORECAST")
    print("-" * 65)

    for day in result["daily_forecast"]:

        print(
            f"{day['date']} | "
            f"Rain: {day['rainfall_mm']} mm | "
            f"Wind: {day['max_wind_speed_kmh']} km/h | "
            f"Temp: {day['max_temperature_c']} C"
        )

    print("\nFORECAST SUMMARY")
    print("-" * 65)

    for key, value in result["summary"].items():
        print(f"{key}: {value}")

    print("\nSource:", result["source"])

    print("\nWEATHER FORECAST SERVICE WORKING!")
