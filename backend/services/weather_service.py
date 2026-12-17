import requests

from backend.utils.config import (
    WEATHER_API_URL,
    HISTORICAL_WEATHER_API_URL,
    API_TIMEOUT,
    TIMEZONE
)


class WeatherService:

    def fetch_data(self, url, params):

        response = requests.get(
            url,
            params=params,
            timeout=API_TIMEOUT
        )

        response.raise_for_status()

        data = response.json()

        if data.get("error"):
            raise RuntimeError(
                data.get("reason", "Weather API error")
            )

        return data

    def validate_location(self, latitude, longitude):

        if not -90 <= latitude <= 90:
            raise ValueError("Invalid latitude")

        if not -180 <= longitude <= 180:
            raise ValueError("Invalid longitude")

    def get_current_weather(self, latitude, longitude):

        self.validate_location(latitude, longitude)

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
                "wind_direction_10m,"
                "weather_code"
            ),

            "timezone": TIMEZONE,
            "wind_speed_unit": "kmh"
        }

        data = self.fetch_data(
            WEATHER_API_URL,
            params
        )

        return {
            "latitude": latitude,
            "longitude": longitude,
            "elevation": data.get("elevation"),
            "timezone": data.get("timezone"),
            "current_weather": data["current"],
            "units": data["current_units"],
            "source": "Open-Meteo"
        }

    def get_recent_weather(
        self,
        latitude,
        longitude,
        past_days=15
    ):

        self.validate_location(latitude, longitude)

        params = {
            "latitude": latitude,
            "longitude": longitude,

            "daily": (
                "precipitation_sum,"
                "rain_sum,"
                "temperature_2m_mean"
            ),

            "hourly": (
                "soil_moisture_0_to_1cm,"
                "soil_moisture_1_to_3cm,"
                "soil_moisture_3_to_9cm"
            ),

            "past_days": past_days,
            "forecast_days": 1,
            "timezone": TIMEZONE
        }

        data = self.fetch_data(
            WEATHER_API_URL,
            params
        )

        return {
            "latitude": latitude,
            "longitude": longitude,
            "timezone": data.get("timezone"),
            "daily": data["daily"],
            "hourly": data["hourly"],
            "daily_units": data["daily_units"],
            "hourly_units": data["hourly_units"],
            "source": "Open-Meteo Forecast API"
        }


# Shared weather service instance
weather_service = WeatherService()
