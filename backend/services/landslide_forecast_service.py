
import requests

from datetime import datetime
from zoneinfo import ZoneInfo

from backend.utils.config import (
    WEATHER_API_URL,
    API_TIMEOUT,
    TIMEZONE
)


class LandslideForecastService:

    def get_combined_weather(
        self,
        latitude,
        longitude,
        forecast_days=7
    ):

        if not -90 <= latitude <= 90:
            raise ValueError("Invalid latitude.")

        if not -180 <= longitude <= 180:
            raise ValueError("Invalid longitude.")

        if not 1 <= forecast_days <= 7:
            raise ValueError(
                "Forecast days must be between 1 and 7."
            )

        params = {
            "latitude": latitude,
            "longitude": longitude,

            "past_days": 15,
            "forecast_days": forecast_days,

            "daily": (
                "rain_sum,"
                "precipitation_sum,"
                "temperature_2m_mean"
            ),

            "hourly": (
                "soil_moisture_0_to_1cm,"
                "soil_moisture_1_to_3cm,"
                "soil_moisture_3_to_9cm"
            ),

            "timezone": TIMEZONE
        }

        response = requests.get(
            WEATHER_API_URL,
            params=params,
            timeout=API_TIMEOUT
        )

        response.raise_for_status()

        data = response.json()

        if "daily" not in data or "hourly" not in data:
            raise ValueError("Incomplete weather data.")

        daily = data["daily"]
        hourly = data["hourly"]

        expected_days = 15 + forecast_days

        if len(daily["time"]) != expected_days:
            raise ValueError(
                "Unexpected number of daily records."
            )

        if len(hourly["time"]) != expected_days * 24:
            raise ValueError(
                "Unexpected number of hourly records."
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

            "fetched_at": datetime.now(
                ZoneInfo(TIMEZONE)
            ).isoformat(),

            "historical_days": 15,
            "forecast_days": forecast_days,

            "daily": daily,
            "hourly": hourly,

            "daily_units": data.get("daily_units"),
            "hourly_units": data.get("hourly_units"),

            "source": "Open-Meteo Weather Forecast API"
        }


landslide_forecast_service = LandslideForecastService()


if __name__ == "__main__":

    result = landslide_forecast_service.get_combined_weather(
        latitude=11.4102,
        longitude=76.6950,
        forecast_days=7
    )

    daily = result["daily"]
    hourly = result["hourly"]

    print("=" * 65)
    print("DISASTERGUARD AI - LANDSLIDE WEATHER DATA")
    print("=" * 65)

    print("\nLocation: Ooty, Tamil Nadu")
    print("Coordinates:", result["location"])
    print("Elevation:", result["elevation_m"], "m")

    print("\nWEATHER DATA SUMMARY")
    print("-" * 65)

    print("Historical days:", result["historical_days"])
    print("Forecast days:", result["forecast_days"])
    print("Total daily records:", len(daily["time"]))
    print("Total hourly records:", len(hourly["time"]))
    print("Start date:", daily["time"][0])
    print("End date:", daily["time"][-1])

    print("\nDAILY WEATHER")
    print("-" * 65)

    for i, date in enumerate(daily["time"]):

        period = "PAST" if i < 15 else "FORECAST"

        print(
            f"{date} | "
            f"{period} | "
            f"Rain: {daily['rain_sum'][i]} mm | "
            f"Temp: {daily['temperature_2m_mean'][i]} C"
        )

    print("\nSOIL MOISTURE DATA")
    print("-" * 65)

    for field in [
        "soil_moisture_0_to_1cm",
        "soil_moisture_1_to_3cm",
        "soil_moisture_3_to_9cm"
    ]:

        values = hourly.get(field, [])

        missing = sum(
            value is None for value in values
        )

        print(f"\nFeature: {field}")
        print("Total values:", len(values))
        print("Missing values:", missing)
        print("First 5 values:", values[:5])

    print("\nDaily units:", result["daily_units"])
    print("Hourly units:", result["hourly_units"])

    print("\nSource:", result["source"])

    print("\nLANDSLIDE WEATHER DATA FETCH SUCCESSFUL!")
