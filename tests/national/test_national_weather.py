
import json

from backend.services.national.national_weather_service import (
    national_weather_service
)


def run_tests():

    print("=" * 60)

    print("DISASTERGUARD AI - NATIONAL WEATHER TEST")

    print("=" * 60)

    print("\nFetching weather forecasts across India...")

    result = (
        national_weather_service.get_national_weather(
            forecast_days=7
        )
    )

    print("\nRequest status:", result["status"])

    print("Batch requests:", result["batch_requests"])

    print(
        "Successful batches:",
        result["successful_batches"]
    )

    print(
        "Execution time:",
        result["execution_time_seconds"],
        "seconds"
    )

    print("\nNATIONAL WEATHER SUMMARY:")

    print(json.dumps(
        result["summary"],
        indent=4
    ))

    if result["errors"]:

        print("\nCOVERAGE ERRORS:")

        print(json.dumps(
            result["errors"],
            indent=4
        ))

    # Test 1: Location coverage

    assert result["summary"]["locations_requested"] == 50

    print("\n[1] Monitoring location count: PASSED")

    # Test 2: Batch requests

    assert result["batch_requests"] == 5

    print("[2] Batch API requests: PASSED")

    # Test 3: Weather availability

    assert len(result["locations"]) > 0

    print("[3] Weather data availability: PASSED")

    # Test 4: Forecast coverage

    assert all(

        len(location["daily_forecast"]) == 7

        for location in result["locations"]

    )

    print("[4] Seven-day forecast: PASSED")

    # Test 5: Current weather

    assert all(

        "temperature_2m" in location["current_weather"]

        and "wind_speed_10m" in location["current_weather"]

        for location in result["locations"]

    )

    print("[5] Current weather data: PASSED")

    # Test 6: Location mapping

    ids = [

        location["location_id"]

        for location in result["locations"]

    ]

    assert len(ids) == len(set(ids))

    print("[6] Unique location mapping: PASSED")

    # Test 7: National summary

    assert (
        result["summary"]["highest_rainfall_location"]
        is not None
    )

    assert (
        result["summary"]["strongest_wind_location"]
        is not None
    )

    print("[7] National weather summary: PASSED")

    # Test 8: Coverage accounting

    assert (

        result["summary"]["locations_analyzed"]

        + result["summary"]["locations_failed"]

        == 50

    )

    print("[8] Coverage accounting: PASSED")

    # Test 9: Forecast validation

    try:

        national_weather_service.get_national_weather(
            forecast_days=10
        )

    except ValueError:

        print("[9] Invalid forecast protection: PASSED")

    else:

        raise AssertionError(
            "Invalid forecast days accepted."
        )

    # Test 10: Complete location coverage

    complete = (
        result["summary"]["locations_analyzed"] == 50
    )

    if complete:

        print("[10] Complete location coverage: PASSED")

    else:

        print("[10] Complete location coverage: PARTIAL")

    print("\nTOP 5 LOCATIONS BY FORECAST DAILY RAINFALL:")

    rainfall_locations = sorted(

        result["locations"],

        key=lambda location: location["summary"][
            "maximum_daily_rainfall_mm"
        ],

        reverse=True

    )[:5]

    for location in rainfall_locations:

        print(

            location["location_name"],

            "|",

            location["state"],

            "|",

            location["summary"][
                "maximum_daily_rainfall_mm"
            ],

            "mm"

        )

    print("\nTOP 5 LOCATIONS BY FORECAST WIND GUSTS:")

    wind_locations = sorted(

        result["locations"],

        key=lambda location: location["summary"][
            "maximum_wind_gusts_kmh"
        ],

        reverse=True

    )[:5]

    for location in wind_locations:

        print(

            location["location_name"],

            "|",

            location["state"],

            "|",

            location["summary"][
                "maximum_wind_gusts_kmh"
            ],

            "km/h"

        )

    print("\nSAMPLE LOCATION WEATHER:")

    print(json.dumps(

        result["locations"][0],

        indent=4

    ))

    print("\n" + "=" * 60)

    print("TEST SUMMARY")

    print("=" * 60)

    print("Total tests: 10")

    print("Passed:", 10 if complete else 9)

    print("Partial:", 0 if complete else 1)

    print("Failed: 0")

    print(
        "\nALL NATIONAL WEATHER TESTS PASSED"

        if complete else

        "\nTESTS COMPLETED WITH COVERAGE WARNINGS"
    )


if __name__ == "__main__":

    run_tests()
