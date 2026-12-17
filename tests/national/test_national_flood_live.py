
import json
import time
import math

from datetime import datetime, timezone

from backend.services.model_loader import model_loader

from backend.services.national.national_weather_service import (
    national_weather_service
)

from backend.services.national.national_flood_service import (
    national_flood_service
)

from backend.services.national.api_budget import (
    national_api_budget
)


TEST_LOCATIONS = [
    {
        "location_id": "FLOOD_TEST_001",
        "location_name": "Guwahati",
        "state": "Assam",
        "latitude": 26.1445,
        "longitude": 91.7362,
        "region": "Northeast",
        "terrain_type": "River valley",
        "monitor_flood": 1,
        "monitor_landslide": 1,
        "monitor_cyclone": 1
    },
    {
        "location_id": "FLOOD_TEST_002",
        "location_name": "Patna",
        "state": "Bihar",
        "latitude": 25.5941,
        "longitude": 85.1376,
        "region": "East",
        "terrain_type": "River plain",
        "monitor_flood": 1,
        "monitor_landslide": 0,
        "monitor_cyclone": 0
    },
    {
        "location_id": "FLOOD_TEST_003",
        "location_name": "Gorakhpur",
        "state": "Uttar Pradesh",
        "latitude": 26.7606,
        "longitude": 83.3732,
        "region": "North",
        "terrain_type": "River plain",
        "monitor_flood": 1,
        "monitor_landslide": 0,
        "monitor_cyclone": 0
    }
]


def run_tests():

    print("=" * 65)
    print("DISASTERGUARD AI - LIVE NATIONAL FLOOD VERIFICATION")
    print("=" * 65)

    started = time.monotonic()

    forecast_days = 7

    # Load actual trained ML models

    model_loader.load_all_models()

    print("\n[1] Trained models loaded: PASSED")

    # Reserve weather API budget

    reservation = national_api_budget.reserve_request(
        len(TEST_LOCATIONS),
        provider="open_meteo_weather"
    )

    if not reservation["allowed"]:
        raise RuntimeError(
            "Insufficient weather API budget."
        )

    print("[2] Weather API budget reserved: PASSED")

    # Retrieve actual weather forecasts

    print("\nRetrieving real weather forecasts...")

    weather_responses = (
        national_weather_service.fetch_weather_batch(
            TEST_LOCATIONS,
            forecast_days
        )
    )

    fetched_at = datetime.now(
        timezone.utc
    ).isoformat()

    assert len(weather_responses) == len(TEST_LOCATIONS)

    print("[3] Live weather retrieval: PASSED")

    assessments = []

    errors = []

    for location, raw_weather in zip(
        TEST_LOCATIONS,
        weather_responses
    ):

        print("\n" + "-" * 65)

        print(
            "LOCATION:",
            location["location_name"],
            "|",
            location["state"]
        )

        try:

            # Process real weather data

            weather = (
                national_weather_service
                .process_location_weather(
                    location,
                    raw_weather,
                    forecast_days
                )
            )

            weather["weather_fetched_at"] = fetched_at

            assert len(
                weather["daily_forecast"]
            ) == forecast_days

            # Manual candidate for verification only

            candidate = {
                "location_id":
                    location["location_id"],

                "location_name":
                    location["location_name"],

                "state":
                    location["state"],

                "screening_index": 0.0,

                "screening_reasons": [
                    "Manually selected live verification location"
                ]
            }

            # Retrieve actual river discharge

            print("Retrieving river discharge...")

            river, retrieval_status = (
                national_flood_service.get_river_data(
                    weather,
                    forecast_days,
                    allow_live_fetch=True
                )
            )

            print("River source:", river["source"])

            print("Retrieval:", retrieval_status)

            print("River units:", river["units"])

            print(
                "River grid:",
                river["river_grid_location"]
            )

            print(
                "Weather grid:",
                weather["weather_grid_location"]
            )

            # Run actual trained XGBoost model

            result = (
                national_flood_service.predict_location(
                    weather,
                    candidate,
                    river,
                    retrieval_status
                )
            )

            assert result["forecast_days_analyzed"] > 0

            for prediction in result["daily_predictions"]:

                assert prediction["predicted_class"] in (0, 1)

                assert math.isfinite(
                    prediction["river_discharge_m3s"]
                )

                assert 0 <= prediction["flood_class_score"] <= 1

            json.dumps(result, allow_nan=False)

            assessments.append(result)

            print("\nDAILY FLOOD ASSESSMENT:")

            print("-" * 65)

            print(
                f"{'Date':<13}"
                f"{'Rain(mm)':>10}"
                f"{'River(m3/s)':>14}"
                f"{'Class':>8}"
                f"{'Score':>10}"
            )

            for item in result["daily_predictions"]:

                print(
                    f"{item['date']:<13}"
                    f"{item['rainfall_mm']:>10.2f}"
                    f"{item['river_discharge_m3s']:>14.2f}"
                    f"{item['predicted_class']:>8}"
                    f"{item['flood_class_score']:>10.4f}"
                )

            print("\nLOCATION SUMMARY:")

            print(
                "Forecast days analyzed:",
                result["forecast_days_analyzed"]
            )

            print(
                "Flood-associated days:",
                result["flood_associated_days"]
            )

            print(
                "Highest flood class score:",
                result["highest_flood_class_score"]
            )

            print(
                "Peak river discharge:",
                result["peak_river_discharge_m3s"],
                "m3/s"
            )

            print(
                "Flagged dates:",
                result["flagged_dates"]
            )

            print(
                "Skipped dates:",
                result["skipped_dates"]
            )

            print("LOCATION VERIFICATION: PASSED")

        except Exception as error:

            errors.append({
                "location": location["location_name"],
                "error": str(error)
            })

            print("LOCATION VERIFICATION: FAILED")

            print("Error:", error)

            retry = national_flood_service.retry_service

            if (
                retry.get_status_code(error)
                in (429, 500, 502, 503, 504)
                or retry.is_retryable(error)
                or retry.is_retryable(
                    getattr(error, "__cause__", None)
                )
            ):
                print("Stopping further live requests.")
                break

    print("\n" + "=" * 65)
    print("API BUDGET STATUS")
    print("=" * 65)

    print("\nWeather API:")

    print(json.dumps(
        national_api_budget.get_usage(
            provider="open_meteo_weather"
        ),
        indent=4
    ))

    print("\nFlood API:")

    print(json.dumps(
        national_flood_service.budget.get_usage(
            provider="open_meteo_flood"
        ),
        indent=4
    ))

    print("\n" + "=" * 65)
    print("FINAL LIVE VERIFICATION SUMMARY")
    print("=" * 65)

    total_predictions = sum(
        item["forecast_days_analyzed"]
        for item in assessments
    )

    print("Configured test locations:", len(TEST_LOCATIONS))

    print("Successfully assessed:", len(assessments))

    print("Failed locations:", len(errors))

    print(
        "Unattempted locations:",
        len(TEST_LOCATIONS) - len(assessments) - len(errors)
    )

    print("Actual ML predictions:", total_predictions)

    print(
        "Flood-associated locations:",
        sum(
            item["flood_associated_days"] > 0
            for item in assessments
        )
    )

    print(
        "Execution time:",
        round(time.monotonic() - started, 2),
        "seconds"
    )

    if errors:

        print("\nERRORS:")

        print(json.dumps(errors, indent=4))

    if len(assessments) == len(TEST_LOCATIONS):

        print("\nALL LIVE FLOOD VERIFICATIONS PASSED")

    elif assessments:

        print("\nLIVE FLOOD VERIFICATION PARTIAL")

    else:

        print("\nLIVE FLOOD VERIFICATION FAILED")

    print(
        "\nNote: Live integration verification "
        "does not establish forecast accuracy."
    )


if __name__ == "__main__":
    run_tests()
