
import math
import requests

from datetime import datetime, timezone

from backend.utils.config import WEATHER_API_URL

from backend.services.national.location_service import (
    national_location_service
)


class NationalWeatherService:

    BATCH_SIZE = 10

    SOURCE = "Open-Meteo Weather Forecast API"

    CURRENT_VARIABLES = [

        "temperature_2m",
        "relative_humidity_2m",
        "precipitation",
        "rain",
        "surface_pressure",
        "wind_speed_10m",
        "wind_gusts_10m",
        "weather_code"

    ]

    DAILY_VARIABLES = [

        "weather_code",
        "temperature_2m_max",
        "temperature_2m_min",
        "precipitation_sum",
        "rain_sum",
        "precipitation_probability_max",
        "wind_speed_10m_max",
        "wind_gusts_10m_max"

    ]

    @staticmethod
    def valid_number(value):

        try:

            return math.isfinite(float(value))

        except (ValueError, TypeError):

            return False

    def fetch_weather_batch(
        self,
        locations,
        forecast_days=7
    ):

        if not locations:

            return []

        params = {

            "latitude": ",".join(

                str(location["latitude"])

                for location in locations

            ),

            "longitude": ",".join(

                str(location["longitude"])

                for location in locations

            ),

            "current": ",".join(
                self.CURRENT_VARIABLES
            ),

            "daily": ",".join(
                self.DAILY_VARIABLES
            ),

            "forecast_days": forecast_days,

            "timezone": "Asia/Kolkata",

            "wind_speed_unit": "kmh"

        }

        response = requests.get(

            WEATHER_API_URL,

            params=params,

            timeout=(10, 45)

        )

        response.raise_for_status()

        data = response.json()

        if isinstance(data, dict):

            if data.get("error"):

                raise ValueError(
                    data.get("reason", "Weather API error")
                )

            data = [data]

        if not isinstance(data, list):

            raise ValueError(
                "Unexpected weather API response."
            )

        if len(data) != len(locations):

            raise ValueError(
                "Weather response count does not match "
                "requested locations."
            )

        return data

    def process_location_weather(
        self,
        location,
        weather,
        forecast_days
    ):

        current = weather.get("current", {})

        daily = weather.get("daily", {})

        dates = daily.get("time", [])

        if len(dates) != forecast_days:

            raise ValueError(
                "Incomplete forecast dates."
            )

        for variable in self.DAILY_VARIABLES:

            values = daily.get(variable, [])

            if len(values) != len(dates):

                raise ValueError(
                    f"Incomplete data: {variable}"
                )

            if not all(
                self.valid_number(value)
                for value in values
            ):

                raise ValueError(
                    f"Invalid forecast values: {variable}"
                )

        for variable in self.CURRENT_VARIABLES:

            if not self.valid_number(
                current.get(variable)
            ):

                raise ValueError(
                    f"Missing current weather: {variable}"
                )

        daily_forecast = []

        for index, date in enumerate(dates):

            daily_forecast.append({

                "date": date,

                "rainfall_mm":
                    float(daily["rain_sum"][index]),

                "precipitation_mm":
                    float(daily["precipitation_sum"][index]),

                "max_temperature_c":
                    float(daily["temperature_2m_max"][index]),

                "min_temperature_c":
                    float(daily["temperature_2m_min"][index]),

                "max_wind_speed_kmh":
                    float(daily["wind_speed_10m_max"][index]),

                "max_wind_gusts_kmh":
                    float(daily["wind_gusts_10m_max"][index]),

                "precipitation_probability":
                    float(
                        daily[
                            "precipitation_probability_max"
                        ][index]
                    ),

                "weather_code":
                    int(daily["weather_code"][index])

            })

        peak_rainfall = max(

            daily_forecast,

            key=lambda day: day["rainfall_mm"]

        )

        peak_wind = max(

            daily_forecast,

            key=lambda day: day["max_wind_gusts_kmh"]

        )

        return {

            "location_id": location["location_id"],

            "location_name": location["location_name"],

            "state": location["state"],

            "region": location["region"],

            "terrain_type": location["terrain_type"],

            "latitude": location["latitude"],

            "longitude": location["longitude"],

            "weather_grid_location": {

                "latitude": weather.get("latitude"),

                "longitude": weather.get("longitude")

            },

            "elevation_m": weather.get("elevation"),

            "monitor_flood": location["monitor_flood"],

            "monitor_landslide":
                location["monitor_landslide"],

            "monitor_cyclone":
                location["monitor_cyclone"],

            "current_weather": current,

            "forecast_start_date": dates[0],

            "forecast_end_date": dates[-1],

            "daily_forecast": daily_forecast,

            "summary": {

                "total_forecast_rainfall_mm": round(

                    sum(
                        day["rainfall_mm"]
                        for day in daily_forecast
                    ),

                    2

                ),

                "maximum_daily_rainfall_mm":
                    peak_rainfall["rainfall_mm"],

                "peak_rainfall_date":
                    peak_rainfall["date"],

                "maximum_wind_speed_kmh": max(

                    day["max_wind_speed_kmh"]

                    for day in daily_forecast

                ),

                "maximum_wind_gusts_kmh":
                    peak_wind["max_wind_gusts_kmh"],

                "peak_wind_date":
                    peak_wind["date"],

                "maximum_precipitation_probability": max(

                    day["precipitation_probability"]

                    for day in daily_forecast

                )

            },

            "source": self.SOURCE

        }

    def create_national_summary(
        self,
        results,
        total_locations
    ):

        if not results:

            return {

                "locations_requested": total_locations,

                "locations_analyzed": 0,

                "locations_failed": total_locations,

                "coverage_percentage": 0,

                "highest_rainfall_location": None,

                "strongest_wind_location": None

            }

        highest_rainfall = max(

            results,

            key=lambda location: location["summary"][
                "maximum_daily_rainfall_mm"
            ]

        )

        strongest_wind = max(

            results,

            key=lambda location: location["summary"][
                "maximum_wind_gusts_kmh"
            ]

        )

        return {

            "locations_requested": total_locations,

            "locations_analyzed": len(results),

            "locations_failed":
                total_locations - len(results),

            "coverage_percentage": round(

                len(results) / total_locations * 100,

                2

            ),

            "highest_rainfall_location": {

                "location_name":
                    highest_rainfall["location_name"],

                "state": highest_rainfall["state"],

                "rainfall_mm": highest_rainfall["summary"][
                    "maximum_daily_rainfall_mm"
                ],

                "date": highest_rainfall["summary"][
                    "peak_rainfall_date"
                ]

            },

            "strongest_wind_location": {

                "location_name":
                    strongest_wind["location_name"],

                "state": strongest_wind["state"],

                "wind_gusts_kmh": strongest_wind["summary"][
                    "maximum_wind_gusts_kmh"
                ],

                "date": strongest_wind["summary"][
                    "peak_wind_date"
                ]

            }

        }

    def get_national_weather(
        self,
        forecast_days=7
    ):

        if (
            not isinstance(forecast_days, int)
            or isinstance(forecast_days, bool)
            or not 1 <= forecast_days <= 7
        ):

            raise ValueError(
                "Forecast days must be between 1 and 7."
            )

        started_at = datetime.now(timezone.utc)

        locations = (
            national_location_service.get_all_locations()
        )

        results = []

        errors = []

        batch_requests = 0

        successful_batches = 0

        for start in range(
            0,
            len(locations),
            self.BATCH_SIZE
        ):

            batch = locations[
                start:start + self.BATCH_SIZE
            ]

            batch_requests += 1

            try:

                weather_data = self.fetch_weather_batch(

                    batch,

                    forecast_days

                )

                successful_batches += 1

            except (
                requests.RequestException,
                ValueError
            ) as error:

                for location in batch:

                    errors.append({

                        "location_id":
                            location["location_id"],

                        "location_name":
                            location["location_name"],

                        "error": str(error)

                    })

                continue

            for location, weather in zip(
                batch,
                weather_data
            ):

                try:

                    processed = (
                        self.process_location_weather(

                            location,

                            weather,

                            forecast_days

                        )
                    )

                    results.append(processed)

                except (
                    ValueError,
                    TypeError,
                    KeyError
                ) as error:

                    errors.append({

                        "location_id":
                            location["location_id"],

                        "location_name":
                            location["location_name"],

                        "error": str(error)

                    })

        completed_at = datetime.now(timezone.utc)

        summary = self.create_national_summary(

            results,

            len(locations)

        )

        if not results:

            status = "failed"

        elif errors:

            status = "partial"

        else:

            status = "success"

        return {

            "status": status,

            "country": "India",

            "forecast_days": forecast_days,

            "started_at": started_at.isoformat(),

            "fetched_at": completed_at.isoformat(),

            "execution_time_seconds": round(

                (
                    completed_at - started_at
                ).total_seconds(),

                2

            ),

            "batch_requests": batch_requests,

            "successful_batches": successful_batches,

            "summary": summary,

            "locations": results,

            "errors": errors,

            "source": self.SOURCE,

            "coverage_type": "Selected monitoring locations",

            "nationwide_complete_coverage": False,

            "disclaimer": (

                "Weather forecasts are subject to change. "

                "Weather conditions alone do not establish "

                "that a disaster will occur. "

                "This is not an official disaster warning."

            )

        }


national_weather_service = NationalWeatherService()
