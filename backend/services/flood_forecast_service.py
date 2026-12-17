
import math
import requests

from backend.utils.config import (
    FLOOD_API_URL,
    API_TIMEOUT
)

from backend.services.forecast_service import (
    forecast_service
)

from backend.services.model_loader import (
    model_loader
)


class FloodForecastService:

    LABELS = {
        0: "Non-flood proxy class",
        1: "Flood-associated proxy class"
    }

    def get_river_forecast(
        self,
        latitude,
        longitude,
        forecast_days=7
    ):

        forecast_service.validate_location(
            latitude,
            longitude
        )

        if not 1 <= forecast_days <= 7:
            raise ValueError(
                "Forecast days must be between 1 and 7."
            )

        params = {
            "latitude": latitude,
            "longitude": longitude,
            "daily": "river_discharge",
            "forecast_days": forecast_days
        }

        response = requests.get(
            FLOOD_API_URL,
            params=params,
            timeout=API_TIMEOUT
        )

        response.raise_for_status()

        data = response.json()

        daily = data.get("daily", {})

        dates = daily.get("time", [])
        discharge = daily.get("river_discharge", [])

        if not dates or len(dates) != len(discharge):
            raise ValueError(
                "Incomplete river discharge forecast."
            )

        units = data.get("daily_units", {})

        return {
            "river_grid_location": {
                "latitude": data.get("latitude"),
                "longitude": data.get("longitude")
            },
            "dates": dates,
            "river_discharge": discharge,
            "units": units,
            "source": "Open-Meteo Flood API (GloFAS)"
        }

    def predict_flood_forecast(
        self,
        latitude,
        longitude,
        forecast_days=7
    ):

        weather = forecast_service.get_forecast_summary(
            latitude=latitude,
            longitude=longitude,
            forecast_days=forecast_days
        )

        river = self.get_river_forecast(
            latitude=latitude,
            longitude=longitude,
            forecast_days=forecast_days
        )

        discharge_by_date = dict(
            zip(
                river["dates"],
                river["river_discharge"]
            )
        )

        daily_predictions = []
        skipped_dates = []

        for day in weather["daily_forecast"]:

            date = day["date"]

            precipitation = day["precipitation_mm"]

            discharge = discharge_by_date.get(date)

            if (
                discharge is None
                or not math.isfinite(float(discharge))
                or discharge < 0
                or not math.isfinite(float(precipitation))
                or precipitation < 0
            ):

                skipped_dates.append({
                    "date": date,
                    "reason": "Missing or invalid forecast data"
                })

                continue

            features = {
                "precipitation_sum": precipitation,
                "river_discharge": discharge,
                "latitude": latitude,
                "longitude": longitude
            }

            result = model_loader.predict(
                disaster="flood",
                input_data=features
            )

            predicted_class = result["predicted_class"]

            daily_predictions.append({
                "date": date,

                "rainfall_mm": day["rainfall_mm"],

                "precipitation_mm": precipitation,

                "river_discharge_m3s": discharge,

                "predicted_class": predicted_class,

                "prediction_label":
                    self.LABELS[predicted_class],

                "model_score": result["model_score"],

                "flood_class_score":
                    result["class_scores"].get("1"),

                "input_features": features
            })

        if not daily_predictions:
            raise ValueError(
                "No valid matching forecast dates."
            )

        flagged_days = [
            day["date"]
            for day in daily_predictions
            if day["predicted_class"] == 1
        ]

        peak_discharge_day = max(
            daily_predictions,
            key=lambda day: day["river_discharge_m3s"]
        )

        peak_model_day = max(
            daily_predictions,
            key=lambda day: day["flood_class_score"]
        )

        summary = {
            "forecast_days_requested": forecast_days,

            "forecast_days_analyzed":
                len(daily_predictions),

            "forecast_days_skipped":
                len(skipped_dates),

            "total_forecast_rainfall_mm":
                weather["summary"]["total_rainfall_mm"],

            "maximum_daily_rainfall_mm":
                weather["summary"][
                    "maximum_daily_rainfall_mm"
                ],

            "peak_river_discharge_m3s":
                peak_discharge_day[
                    "river_discharge_m3s"
                ],

            "peak_river_discharge_date":
                peak_discharge_day["date"],

            "flood_associated_days": len(flagged_days),

            "flagged_dates": flagged_days,

            "highest_flood_class_score":
                peak_model_day["flood_class_score"],

            "highest_flood_score_date":
                peak_model_day["date"],

            "overall_assessment": (
                "Flood-associated conditions identified "
                "by the experimental model"
                if flagged_days
                else
                "No flood-associated classifications "
                "among analyzed forecast dates"
            )
        }

        return {
            "disaster": "flood",

            "location": {
                "latitude": latitude,
                "longitude": longitude
            },

            "weather_grid_location":
                weather["weather_grid_location"],

            "river_grid_location":
                river["river_grid_location"],

            "forecast_start_date":
                weather["forecast_start_date"],

            "forecast_end_date":
                weather["forecast_end_date"],

            "fetched_at": weather["fetched_at"],

            "summary": summary,

            "daily_predictions": daily_predictions,

            "skipped_dates": skipped_dates,

            "data_sources": [
                weather["source"],
                river["source"]
            ],

            "model": "XGBoost",

            "experimental": True,

            "disclaimer": (
                "Experimental classifications using "
                "forecast environmental data. Model scores "
                "are not calibrated flood probabilities. "
                "Forecast accuracy has not been validated. "
                "This is not an official flood warning "
                "or a guarantee of safety."
            )
        }


flood_forecast_service = FloodForecastService()


if __name__ == "__main__":

    model_loader.load_all_models()

    result = flood_forecast_service.predict_flood_forecast(
        latitude=12.4213,
        longitude=76.6931,
        forecast_days=7
    )

    print("=" * 70)
    print("DISASTERGUARD AI - FLOOD FORECAST")
    print("=" * 70)

    print("\nLocation: Srirangapatna, Karnataka")

    print("Coordinates:", result["location"])

    print("River grid:", result["river_grid_location"])

    print(
        "Forecast period:",
        result["forecast_start_date"],
        "to",
        result["forecast_end_date"]
    )

    print("\nDAILY FLOOD FORECAST CLASSIFICATIONS")
    print("-" * 70)

    for day in result["daily_predictions"]:

        print(f"\nDate: {day['date']}")

        print(
            "Rainfall:",
            day["rainfall_mm"],
            "mm"
        )

        print(
            "River discharge:",
            day["river_discharge_m3s"],
            "m3/s"
        )

        print(
            "Prediction:",
            day["prediction_label"]
        )

        print(
            "Flood class score:",
            round(day["flood_class_score"], 4)
        )

    print("\nFORECAST SUMMARY")
    print("-" * 70)

    for key, value in result["summary"].items():
        print(f"{key}: {value}")

    print("\nSkipped dates:", result["skipped_dates"])

    print("\nData sources:", result["data_sources"])

    print("\nDisclaimer:", result["disclaimer"])

    print("\nFLOOD FORECAST SERVICE WORKING!")
