
import json

from backend.services.national.district_weather_service import (
    district_weather_service
)


def run_tests():

    service = district_weather_service

    print("=" * 65)
    print("DISASTERGUARD AI - LIVE DISTRICT WEATHER TEST")
    print("=" * 65)

    # Retrieve only 10 districts initially.

    print("\nRetrieving weather for 10 districts...")

    first = service.assess_district_weather(

        forecast_days=7,

        limit=10,

        allow_live_fetch=True

    )

    weather = first["weather"]

    screening = first["screening"]

    summary = weather["summary"]

    print("\nWEATHER SUMMARY:")

    print(json.dumps(
        summary,
        indent=4
    ))

    if weather["errors"]:

        print("\nWEATHER ERRORS:")

        print(json.dumps(
            weather["errors"],
            indent=4
        ))

    # Test 1: Requested district count

    assert summary["locations_requested"] == 10

    print("\n[1] Requested district count: PASSED")

    # Test 2: Live weather availability

    assert summary["locations_analyzed"] > 0

    print("[2] Weather availability: PASSED")

    # Test 3: Forecast length

    for location in weather["locations"]:

        assert len(
            location["daily_forecast"]
        ) == 7

    print("[3] Seven-day forecasts: PASSED")

    # Test 4: Forecast dates

    for location in weather["locations"]:

        assert service.valid_forecast(
            location,
            7
        )

    print("[4] Forecast date validation: PASSED")

    # Test 5: Current weather

    for location in weather["locations"]:

        assert location["current_weather"]

    print("[5] Current weather data: PASSED")

    # Test 6: Request accounting

    assert (

        summary["cache_hits"]

        + summary["live_locations"]

        == summary["locations_analyzed"]

    )

    assert (

        summary["locations_analyzed"]

        + summary["locations_failed"]

        == 10

    )

    print("[6] Request accounting: PASSED")

    # Test 7: Cache-only retrieval

    second = service.get_district_weather(

        forecast_days=7,

        limit=10,

        allow_live_fetch=False

    )

    assert second["batch_requests"] == 0

    assert second["summary"][
        "attempted_locations"
    ] == 0

    assert second["summary"][
        "cache_hits"
    ] == summary["locations_analyzed"]

    print("[7] Cache reuse: PASSED")

    # Test 8: Budget protection

    assert (

        second["api_budget"]["locations_used"]

        == weather["api_budget"]["locations_used"]

    )

    print("[8] Cache budget protection: PASSED")

    # Test 9: Screening integration

    assert screening["summary"][
        "locations_screened"
    ] == summary["locations_analyzed"]

    print("[9] Weather screening integration: PASSED")

    # Test 10: JSON compatibility

    json.dumps(
        first,
        allow_nan=False
    )

    print("[10] JSON compatibility: PASSED")

    print("\nSCREENING SUMMARY:")

    print(json.dumps(

        screening["summary"],

        indent=4

    ))

    print("\nDISTRICT WEATHER RESULTS:")

    for location in weather["locations"]:

        metrics = location["summary"]

        print(

            location["location_name"],

            "|",

            location["state"],

            "| Rainfall:",

            metrics["total_forecast_rainfall_mm"],

            "mm",

            "| Gusts:",

            metrics["maximum_wind_gusts_kmh"],

            "km/h",

            "|",

            location["retrieval_status"]

        )

    print("\nSCREENING CANDIDATES:")

    for disaster, candidates in screening[
        "candidates"
    ].items():

        print(
            f"\n{disaster.upper()}: {len(candidates)}"
        )

        for candidate in candidates:

            print(

                candidate["location_name"],

                "| Index:",

                candidate["screening_index"]

            )

    print("\nAPI BUDGET:")

    print(json.dumps(

        second["api_budget"],

        indent=4

    ))

    print("\nCACHE STATUS:")

    print(json.dumps(

        second["cache_status"],

        indent=4

    ))

    print("\nFirst retrieval time:",

          weather["execution_time_seconds"],

          "seconds")

    print("Cached retrieval time:",

          second["execution_time_seconds"],

          "seconds")

    print("\n" + "=" * 65)
    print("TEST SUMMARY")
    print("=" * 65)

    print("Total tests: 10")
    print("Passed: 10")
    print("Failed: 0")

    print("\nALL DISTRICT WEATHER TESTS PASSED")


if __name__ == "__main__":

    run_tests()
