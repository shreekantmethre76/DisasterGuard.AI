
import json
import math
import time

from unittest.mock import patch

from backend.services.model_loader import (
    model_loader
)

from backend.services.national.national_landslide_service import (
    national_landslide_service
)


TEST_LOCATIONS = [

    {
        "location_id": "LIVE_LS_001",
        "location_name": "Munnar",
        "state": "Kerala",
        "latitude": 10.0889,
        "longitude": 77.0595
    },

    {
        "location_id": "LIVE_LS_002",
        "location_name": "Ooty",
        "state": "Tamil Nadu",
        "latitude": 11.4102,
        "longitude": 76.6950
    },

    {
        "location_id": "LIVE_LS_003",
        "location_name": "Joshimath",
        "state": "Uttarakhand",
        "latitude": 30.5550,
        "longitude": 79.5660
    }

]


def run_tests():

    print("=" * 65)
    print("DISASTERGUARD AI - LIVE NATIONAL LANDSLIDE TEST")
    print("=" * 65)

    started = time.monotonic()

    service = national_landslide_service

    forecast_days = 7

    # Load our existing trained models.

    model_loader.load_all_models()

    features = model_loader.get_features(
        "landslide"
    )

    assert len(features) == 22

    print("\n[1] Landslide model loading: PASSED")

    print("[2] Model feature availability: PASSED")

    successful = []

    errors = []

    provider_stopped = False

    budget_before = service.budget.get_usage(
        provider=service.PROVIDER
    )

    for location in TEST_LOCATIONS:

        print("\n" + "=" * 65)

        print(
            "LOCATION:",
            location["location_name"],
            "|",
            location["state"]
        )

        print("=" * 65)

        try:

            prediction, retrieval_status = (
                service.get_location_prediction(

                    location,

                    forecast_days,

                    allow_live_fetch=(
                        not provider_stopped
                    )

                )
            )

            # These are manually selected test locations,
            # not genuine rainfall-screening candidates.

            candidate = {

                "screening_index": 0.0,

                "screening_reasons": [
                    "Manual live integration test"
                ],

                "flagged_dates": []

            }

            assert service.validate_prediction(
                prediction,
                forecast_days
            )

            daily = prediction["daily_predictions"]

            assert len(daily) == forecast_days

            for day in daily:

                assert day["feature_count"] == 22

                assert set(
                    day["input_features"]
                ) == set(features)

                assert all(

                    math.isfinite(float(value))

                    for value in
                    day["input_features"].values()

                )

                assert day["predicted_class"] in (
                    0, 1
                )

                assert (
                    0 <= day["model_score"] <= 1
                )

                assert (
                    0 <= day["landslide_class_score"] <= 1
                )

            assessment = service.format_assessment(

                location,

                candidate,

                prediction,

                retrieval_status

            )

            json.dumps(
                assessment,
                allow_nan=False
            )

            assert assessment[
                "confirmed_disaster"
            ] is False

            assert assessment[
                "forecast_accuracy_validated"
            ] is False

            print(
                "Retrieval status:",
                retrieval_status
            )

            print(
                "Forecast start:",
                assessment["forecast_start_date"]
            )

            print(
                "Forecast end:",
                assessment["forecast_end_date"]
            )

            print(
                "Forecast days analyzed:",
                assessment["forecast_days_analyzed"]
            )

            terrain = assessment["terrain_features"]

            print("\nTERRAIN INFORMATION:")

            print(
                "Elevation:",
                round(terrain["elevation_m"], 2),
                "m"
            )

            print(
                "Slope:",
                round(terrain["slope_degree"], 2),
                "degrees"
            )

            print(
                "Elevation standard deviation:",
                round(terrain["elevation_std_m"], 2),
                "m"
            )

            print(
                "Local relief:",
                round(terrain["local_relief_m"], 2),
                "m"
            )

            print("\nDAILY LANDSLIDE ASSESSMENTS:")

            for day in assessment["daily_predictions"]:

                print(

                    day["assessment_date"],

                    "| Rain 7d:",
                    round(day["rainfall_7d_mm"], 2),

                    "mm | Soil moisture:",
                    round(
                        day["estimated_soil_moisture_7d"],
                        4
                    ),

                    "| Class:",
                    day["predicted_class"],

                    "| Score:",
                    round(
                        day["landslide_class_score"],
                        4
                    )

                )

            print(
                "\nLandslide-associated days:",
                assessment["landslide_associated_days"]
            )

            print(
                "Flagged dates:",
                assessment["flagged_dates"]
            )

            print(
                "Highest landslide class score:",
                round(
                    assessment[
                        "highest_landslide_class_score"
                    ],
                    4
                )
            )

            # Verify cache reuse without external calls.

            cache_started = time.monotonic()

            with patch.object(

                service.prediction_service,

                "predict_landslide_forecast",

                side_effect=AssertionError(
                    "Unexpected live prediction request."
                )

            ) as live_predict:

                cached, cached_status = (
                    service.get_location_prediction(

                        location,

                        forecast_days,

                        allow_live_fetch=False

                    )
                )

                live_predict.assert_not_called()

            assert cached_status == "cached"

            assert (
                cached["daily_predictions"]
                == prediction["daily_predictions"]
            )

            print(
                "Cache reuse: PASSED"
            )

            print(
                "Cache retrieval time:",
                round(
                    time.monotonic() - cache_started,
                    3
                ),
                "seconds"
            )

            successful.append(assessment)

            print("\nLOCATION VERIFICATION: PASSED")

        except Exception as error:

            errors.append({

                "location":
                    location["location_name"],

                "error_type":
                    type(error).__name__,

                "error":
                    str(error)

            })

            print(
                "\nLOCATION VERIFICATION: FAILED"
            )

            print("Error:", error)

            if service.should_stop_provider(error):

                provider_stopped = True

                print(
                    "Provider temporarily unavailable. "
                    "Remaining locations will use cache only."
                )

    budget_after = service.budget.get_usage(
        provider=service.PROVIDER
    )

    print("\n" + "=" * 65)

    print("FINAL LIVE VERIFICATION SUMMARY")

    print("=" * 65)

    print(
        "Locations requested:",
        len(TEST_LOCATIONS)
    )

    print(
        "Locations verified:",
        len(successful)
    )

    print(
        "Locations failed:",
        len(errors)
    )

    print(
        "Daily classifications generated:",
        sum(

            item["forecast_days_analyzed"]

            for item in successful

        )
    )

    print(
        "Locations with landslide-associated classifications:",
        sum(

            item["landslide_associated_days"] > 0

            for item in successful

        )
    )

    print(
        "Model features:",
        len(features)
    )

    print(
        "Live location assessments:",
        sum(

            item["retrieval_status"] == "live"

            for item in successful

        )
    )

    print(
        "Cached location assessments:",
        sum(

            item["retrieval_status"] == "cached"

            for item in successful

        )
    )

    print(
        "Cache reuse verified:",
        bool(successful)
    )

    print(
        "Detailed assessment budget consumed:",
        budget_after["locations_used"]
        - budget_before["locations_used"]
    )

    print(
        "Remaining daily assessment budget:",
        budget_after["remaining_locations"]
    )

    print(
        "Provider stopped:",
        provider_stopped
    )

    print(
        "Forecast accuracy validated: False"
    )

    print(
        "Source compatibility validated: False"
    )

    print(
        "Full national weather refresh: Not performed"
    )

    print(
        "Total execution time:",
        round(
            time.monotonic() - started,
            2
        ),
        "seconds"
    )

    if errors:

        print("\nERROR DETAILS:")

        print(json.dumps(
            errors,
            indent=4
        ))

    if len(successful) == len(TEST_LOCATIONS):

        print(
            "\nALL LIVE LANDSLIDE LOCATION "
            "VERIFICATIONS PASSED"
        )

    elif successful:

        print(
            "\nLIVE LANDSLIDE VERIFICATION PARTIAL"
        )

    else:

        print(
            "\nLIVE LANDSLIDE VERIFICATION FAILED"
        )

        raise SystemExit(1)

    print(
        "\nNote: These are experimental environmental "
        "classifications, not confirmed landslide events "
        "or calibrated disaster probabilities."
    )


if __name__ == "__main__":

    run_tests()

