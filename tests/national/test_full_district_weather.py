
import json
import argparse

from backend.services.national.national_weather_monitor import (
    national_weather_monitor
)


def run_tests(allow_live_fetch=False):

    monitor = national_weather_monitor

    print("=" * 65)

    print("DISASTERGUARD AI - FULL INDIA WEATHER MONITOR")

    print("=" * 65)

    print("\nLive retrieval:", allow_live_fetch)

    print("Configured district points: 786")

    print("Forecast period: 7 days")

    print("\nStarting national weather monitoring...")

    print("Full live retrieval may take several minutes.")

    result = monitor.run_monitoring(

        forecast_days=7,

        allow_live_fetch=allow_live_fetch

    )

    summary = result["summary"]

    print("\nNATIONAL WEATHER SUMMARY:")

    print(json.dumps(
        summary,
        indent=4
    ))

    # Test 1: Configured district coverage

    assert summary[
        "configured_districts"
    ] == 786

    print("\n[1] District configuration: PASSED")

    # Test 2: State coverage

    assert summary[
        "configured_states_and_territories"
    ] == 36

    print("[2] State configuration: PASSED")

    # Test 3: Weather accounting

    weather = result["weather"]

    assert (

        weather["summary"]["locations_analyzed"]

        + weather["summary"]["locations_failed"]

        == 786

    )

    print("[3] Weather accounting: PASSED")

    # Test 4: Cache and live retrieval accounting

    assert (

        summary["cached_locations"]

        + summary["live_locations"]

        == summary["districts_with_weather"]

    )

    print("[4] Retrieval accounting: PASSED")

    # Test 5: Screening coverage

    assert (

        summary["districts_screened"]

        <= summary["districts_with_weather"]

    )

    print("[5] Screening coverage: PASSED")

    # Test 6: State-level accounting

    assert sum(

        state["configured_districts"]

        for state in result["state_summary"]

    ) == 786

    assert sum(

        state["districts_screened"]

        for state in result["state_summary"]

    ) == summary["districts_screened"]

    print("[6] State-level accounting: PASSED")

    # Test 7: Flood candidate limit

    assert len(

        result["selected_candidates"]["flood"]

    ) <= monitor.max_flood_candidates

    print("[7] Flood candidate limit: PASSED")

    # Test 8: Landslide candidate limit

    assert len(

        result["selected_candidates"]["landslide"]

    ) <= monitor.max_landslide_candidates

    print("[8] Landslide candidate limit: PASSED")

    # Test 9: API budget

    assert (

        result["api_budget"]["locations_used"]

        <= result["api_budget"]["daily_location_limit"]

    )

    print("[9] API budget protection: PASSED")

    # Test 10: Forecast validation

    for location in weather["locations"]:

        assert monitor.weather_service.valid_forecast(

            location,

            7

        )

    print("[10] Forecast date validation: PASSED")

    # Test 11: JSON compatibility

    json.dumps(
        result,
        allow_nan=False
    )

    print("[11] JSON compatibility: PASSED")

    # Test 12: Cache-only verification

    cached = monitor.run_monitoring(

        forecast_days=7,

        allow_live_fetch=False

    )

    assert cached["summary"][
        "external_batch_requests"
    ] == 0

    assert (

        cached["api_budget"]["locations_used"]

        == result["api_budget"]["locations_used"]

    )

    print("[12] Cache-only protection: PASSED")

    print("\nSTATE-WISE WEATHER COVERAGE:")

    print("-" * 90)

    for state in result["state_summary"]:

        print(

            f"{state['state']:35}",

            f"Weather: "

            f"{state['districts_with_weather']:3}/"

            f"{state['configured_districts']:3}",

            f"| Flood: {state['flood_candidates']:3}",

            f"| Landslide: "

            f"{state['landslide_candidates']:3}",

            f"| Wind: "

            f"{state['strong_wind_candidates']:3}"

        )

    print("\nTOP FLOOD SCREENING CANDIDATES:")

    for candidate in result[
        "selected_candidates"
    ]["flood"][:10]:

        print(

            candidate["location_name"],

            "|",

            candidate["state"],

            "| Index:",

            candidate["screening_index"],

            "| Dates:",

            candidate["flagged_dates"]

        )

    print("\nTOP LANDSLIDE SCREENING CANDIDATES:")

    for candidate in result[
        "selected_candidates"
    ]["landslide"][:10]:

        print(

            candidate["location_name"],

            "|",

            candidate["state"],

            "| Index:",

            candidate["screening_index"],

            "| Dates:",

            candidate["flagged_dates"]

        )

    print("\nTOP STRONG-WIND CANDIDATES:")

    for candidate in result[
        "selected_candidates"
    ]["strong_wind"][:10]:

        print(

            candidate["location_name"],

            "|",

            candidate["state"],

            "| Gusts:",

            candidate["weather_metrics"][
                "maximum_wind_gusts_kmh"
            ],

            "km/h"

        )

    if weather["errors"]:

        print("\nFIRST FIVE WEATHER ERRORS:")

        print(json.dumps(

            weather["errors"][:5],

            indent=4

        ))

    print("\nAPI BUDGET:")

    print(json.dumps(

        result["api_budget"],

        indent=4

    ))

    print("\nCACHE STATUS:")

    print(json.dumps(

        result["cache_status"],

        indent=4

    ))

    print("\nFirst cycle duration:",

          result["execution_time_seconds"],

          "seconds")

    print("Cached cycle duration:",

          cached["execution_time_seconds"],

          "seconds")

    print("\n" + "=" * 65)

    print("TEST SUMMARY")

    print("=" * 65)

    print("Total structural tests: 12")

    print("Passed: 12")

    print("Failed: 0")

    print("\nMonitoring status:", result["status"])

    print(

        "Districts screened:",

        summary["districts_screened"],

        "/ 786"

    )

    if summary["districts_screened"] == 786:

        print(

            "\nALL CONFIGURED DISTRICT POINTS "

            "SUCCESSFULLY SCREENED"

        )

    else:

        print(

            "\nWARNING: DISTRICT WEATHER COVERAGE "

            "IS INCOMPLETE"

        )

    print("\nALL STRUCTURAL TESTS PASSED")


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(

        "--live",

        action="store_true",

        help="Allow external weather retrieval"

    )

    args = parser.parse_args()

    run_tests(
        allow_live_fetch=args.live
    )
