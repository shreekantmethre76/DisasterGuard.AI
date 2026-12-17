
from backend.services.model_loader import (
    model_loader
)

from backend.services.landslide_forecast_features import (
    landslide_forecast_features
)


class LandslideForecastPrediction:

    LABELS = {
        0: "Background-like environmental conditions",
        1: "Landslide-associated environmental conditions"
    }

    def predict_landslide_forecast(
        self,
        latitude,
        longitude,
        forecast_days=7
    ):

        data = (
            landslide_forecast_features.get_forecast_features(
                latitude=latitude,
                longitude=longitude,
                forecast_days=forecast_days
            )
        )

        daily_predictions = []

        for day in data["daily_features"]:

            features = day["features"]

            result = model_loader.predict(
                disaster="landslide",
                input_data=features
            )

            predicted_class = result["predicted_class"]

            daily_predictions.append({
                "assessment_date":
                    day["assessment_date"],

                "weather_start_date":
                    day["weather_start_date"],

                "weather_end_date":
                    day["weather_end_date"],

                "rainfall_1d_mm":
                    features["rainfall_1d"],

                "rainfall_3d_mm":
                    features["rainfall_3d"],

                "rainfall_7d_mm":
                    features["rainfall_7d"],

                "rainfall_15d_mm":
                    features["rainfall_15d"],

                "estimated_soil_moisture_7d":
                    features["soil_moisture_7d"],

                "predicted_class":
                    predicted_class,

                "prediction_label":
                    self.LABELS[predicted_class],

                "model_score":
                    result["model_score"],

                "landslide_class_score":
                    result["class_scores"]["1"],

                "feature_count":
                    day["feature_count"],

                "input_features":
                    features
            })

        if not daily_predictions:
            raise ValueError(
                "No valid landslide assessment dates."
            )

        flagged_dates = [
            day["assessment_date"]
            for day in daily_predictions
            if day["predicted_class"] == 1
        ]

        highest_score_day = max(
            daily_predictions,
            key=lambda day: day["landslide_class_score"]
        )

        first_day = daily_predictions[0]
        last_day = daily_predictions[-1]

        summary = {
            "forecast_days_requested":
                forecast_days,

            "forecast_days_analyzed":
                len(daily_predictions),

            "landslide_associated_days":
                len(flagged_dates),

            "background_like_days":
                len(daily_predictions) - len(flagged_dates),

            "flagged_dates":
                flagged_dates,

            "highest_landslide_class_score":
                highest_score_day["landslide_class_score"],

            "highest_score_date":
                highest_score_day["assessment_date"],

            "initial_rolling_rainfall_15d_mm":
                first_day["rainfall_15d_mm"],

            "final_rolling_rainfall_15d_mm":
                last_day["rainfall_15d_mm"],

            "initial_estimated_soil_moisture_7d":
                first_day["estimated_soil_moisture_7d"],

            "final_estimated_soil_moisture_7d":
                last_day["estimated_soil_moisture_7d"],

            "overall_assessment": (
                "Landslide-associated environmental "
                "classifications identified"
                if flagged_dates
                else
                "No landslide-associated classifications "
                "among analyzed dates"
            )
        }

        return {
            "disaster": "landslide",

            "location": data["location"],

            "forecast_start_date":
                first_day["assessment_date"],

            "forecast_end_date":
                last_day["assessment_date"],

            "terrain_features":
                data["terrain_features"],

            "summary": summary,

            "daily_predictions":
                daily_predictions,

            "data_sources": [
                data["source"],
                "Open-Meteo Elevation API"
            ],

            "soil_moisture_method":
                data["soil_moisture_method"],

            "source_compatibility_validated":
                False,

            "forecast_accuracy_validated":
                False,

            "model": "XGBoost",

            "experimental": True,

            "disclaimer": (
                "Experimental environmental classifications "
                "using recent and forecast weather data. "
                "Forecast soil moisture differs from the "
                "ERA5-Land training source. "
                "Model scores are not calibrated landslide "
                "probabilities. Terrain features are "
                "coarse-scale estimates. "
                "Assessment windows exclude weather on "
                "the assessment date itself. "
                "This is not an official landslide warning "
                "or a guarantee of safety."
            )
        }


landslide_forecast_prediction = (
    LandslideForecastPrediction()
)


if __name__ == "__main__":

    model_loader.load_all_models()

    result = (
        landslide_forecast_prediction
        .predict_landslide_forecast(
            latitude=11.4102,
            longitude=76.6950,
            forecast_days=7
        )
    )

    print("=" * 70)
    print("DISASTERGUARD AI - LANDSLIDE FORECAST")
    print("=" * 70)

    print("\nLocation: Ooty, Tamil Nadu")

    print("Coordinates:", result["location"])

    print(
        "Forecast period:",
        result["forecast_start_date"],
        "to",
        result["forecast_end_date"]
    )

    print("\nTERRAIN FEATURES")
    print("-" * 70)

    for key, value in result["terrain_features"].items():
        print(f"{key}: {value:.4f}")

    print("\nDAILY LANDSLIDE ASSESSMENTS")
    print("-" * 70)

    for day in result["daily_predictions"]:

        print("\nDate:", day["assessment_date"])

        print(
            "Rolling rainfall 7d:",
            round(day["rainfall_7d_mm"], 4),
            "mm"
        )

        print(
            "Rolling rainfall 15d:",
            round(day["rainfall_15d_mm"], 4),
            "mm"
        )

        print(
            "Estimated soil moisture 7d:",
            round(
                day["estimated_soil_moisture_7d"],
                4
            )
        )

        print(
            "Prediction:",
            day["prediction_label"]
        )

        print(
            "Landslide class score:",
            round(
                day["landslide_class_score"],
                4
            )
        )

        print(
            "Feature count:",
            day["feature_count"]
        )

    print("\nFORECAST SUMMARY")
    print("-" * 70)

    for key, value in result["summary"].items():
        print(f"{key}: {value}")

    print("\nMODEL INFORMATION")
    print("-" * 70)

    print("Model:", result["model"])

    print(
        "Source compatibility validated:",
        result["source_compatibility_validated"]
    )

    print(
        "Forecast accuracy validated:",
        result["forecast_accuracy_validated"]
    )

    print("Data sources:", result["data_sources"])

    print("\nDisclaimer:", result["disclaimer"])

    assert len(result["daily_predictions"]) == 7

    assert all(
        day["feature_count"] == 22
        for day in result["daily_predictions"]
    )

    assert all(
        day["predicted_class"] in [0, 1]
        for day in result["daily_predictions"]
    )

    print("\nLANDSLIDE FORECAST SERVICE WORKING!")
