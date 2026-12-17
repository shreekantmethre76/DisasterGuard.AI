
import json

from datetime import date, timedelta

from backend.services.national.weather_screening_service import (
    weather_screening_service
)


def create_location(
    location_id,
    location_name,
    state,
    rainfall,
    wind_gusts,
    precipitation=None
):

    if precipitation is None:

        precipitation = rainfall

    daily_forecast = []

    start_date = date.today()

    for index in range(len(rainfall)):

        daily_forecast.append({

            "date": (

                start_date
                + timedelta(days=index)

            ).isoformat(),

            "rainfall_mm": rainfall[index],

            "precipitation_mm": precipitation[index],

            "max_wind_gusts_kmh": wind_gusts[index]

        })

    return {

        "location_id": location_id,

        "location_name": location_name,

        "state": state,

        "latitude": 12.0,

        "longitude": 76.0,

        "monitor_flood": 1,

        "monitor_landslide": 1,

        "monitor_cyclone": 1,

        "daily_forecast": daily_forecast

    }


def get_types(result):

    return {

        candidate["disaster_type"]

        for candidate in result["candidates"]

    }


def run_tests():

    service = weather_screening_service

    print("=" * 65)

    print("DISASTERGUARD AI - WEATHER SCREENING TEST")

    print("=" * 65)

    # Simulated weather data only.

    normal = create_location(

        "TEST001",

        "Normal weather sample",

        "Karnataka",

        [0, 2, 1, 0, 3, 0, 0],

        [20, 22, 25, 18, 21, 20, 19]

    )

    heavy_rain = create_location(

        "TEST002",

        "Heavy rainfall sample",

        "Assam",

        [10, 85, 20, 5, 0, 0, 0],

        [20] * 7

    )

    sustained_rain = create_location(

        "TEST003",

        "Sustained rainfall sample",

        "Kerala",

        [35, 40, 45, 20, 10, 5, 5],

        [25] * 7

    )

    strong_wind = create_location(

        "TEST004",

        "Strong wind sample",

        "Odisha",

        [0] * 7,

        [25, 40, 85, 70, 30, 20, 15]

    )

    # Test 1: Normal weather

    result = service.screen_location(normal)

    assert result["candidate_count"] == 0

    print("\n[1] Normal weather screening: PASSED")

    # Test 2: Heavy rainfall

    result = service.screen_location(heavy_rain)

    assert "flood" in get_types(result)

    print("[2] Heavy rainfall screening: PASSED")

    # Test 3: Sustained rainfall

    result = service.screen_location(
        sustained_rain
    )

    assert "landslide" in get_types(result)

    print("[3] Sustained rainfall screening: PASSED")

    # Test 4: Strong winds

    result = service.screen_location(strong_wind)

    assert "strong_wind" in get_types(result)

    assert "cyclone" not in get_types(result)

    print("[4] Strong wind screening: PASSED")

    # Test 5: Monitoring flag protection

    disabled = dict(heavy_rain)

    disabled["monitor_flood"] = 0

    result = service.screen_location(disabled)

    assert "flood" not in get_types(result)

    print("[5] Monitoring flag protection: PASSED")

    # Test 6: Missing forecast

    invalid = dict(normal)

    invalid["daily_forecast"] = []

    try:

        service.screen_location(invalid)

    except ValueError:

        print("[6] Missing forecast protection: PASSED")

    else:

        raise AssertionError(
            "Missing forecast accepted."
        )

    # Test 7: Invalid weather values

    invalid_number = create_location(

        "TEST005",

        "Invalid weather sample",

        "Karnataka",

        [0, None, 0, 0, 0, 0, 0],

        [20] * 7

    )

    try:

        service.screen_location(invalid_number)

    except ValueError:

        print("[7] Invalid weather protection: PASSED")

    else:

        raise AssertionError(
            "Invalid weather accepted."
        )

    # Test 8: National screening

    weather_result = {

        "status": "success",

        "forecast_days": 7,

        "summary": {

            "locations_requested": 4

        },

        "locations": [

            normal,

            heavy_rain,

            sustained_rain,

            strong_wind

        ]

    }

    national = service.screen_national_weather(
        weather_result
    )

    assert national["status"] == "success"

    assert national["summary"][
        "locations_screened"
    ] == 4

    assert national["summary"][
        "locations_with_candidates"
    ] == 3

    print("[8] National weather screening: PASSED")

    # Test 9: Candidate ranking

    for candidates in national[
        "candidates"
    ].values():

        scores = [

            item["screening_index"]

            for item in candidates

        ]

        assert scores == sorted(
            scores,
            reverse=True
        )

    print("[9] Candidate ranking: PASSED")

    # Test 10: Partial coverage

    partial_weather = dict(weather_result)

    partial_weather["summary"] = {

        "locations_requested": 5

    }

    partial_weather["locations"] = [

        normal,

        heavy_rain,

        sustained_rain,

        strong_wind,

        invalid_number

    ]

    partial = service.screen_national_weather(
        partial_weather
    )

    assert partial["status"] == "partial"

    assert partial["summary"][
        "screening_errors"
    ] == 1

    assert partial["summary"][
        "coverage_percentage"
    ] == 80.0

    print("[10] Partial coverage handling: PASSED")

    # Test 11: No false disaster confirmation

    for candidates in national[
        "candidates"
    ].values():

        for candidate in candidates:

            assert candidate[
                "confirmed_disaster"
            ] is False

            assert candidate[
                "ml_prediction_generated"
            ] is False

    print("[11] Disaster confirmation protection: PASSED")

    # Test 12: JSON compatibility

    json.dumps(
        national,
        allow_nan=False
    )

    print("[12] JSON compatibility: PASSED")

    print("\nNATIONAL SCREENING SUMMARY:")

    print(

        json.dumps(
            national["summary"],
            indent=4
        )

    )

    print("\nSCREENING CANDIDATES:")

    for disaster, candidates in national[
        "candidates"
    ].items():

        print(f"\n{disaster.upper()}:")

        for candidate in candidates:

            print(

                candidate["location_name"],

                "| Screening index:",

                candidate["screening_index"],

                "| Reasons:",

                ", ".join(

                    candidate["screening_reasons"]

                )

            )

    print("\n" + "=" * 65)

    print("TEST SUMMARY")

    print("=" * 65)

    print("Total tests: 12")

    print("Passed: 12")

    print("Failed: 0")

    print("External API requests: 0")

    print("\nALL WEATHER SCREENING TESTS PASSED")


if __name__ == "__main__":

    run_tests()
