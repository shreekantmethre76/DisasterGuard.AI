
import json

from unittest.mock import Mock, patch

from backend.services.national.national_assessment_service import (
    NationalAssessmentService
)


def create_service():

    weather = Mock()

    flood = Mock()

    earthquake = Mock()

    cyclone = Mock()

    landslide = Mock()

    weather.run_monitoring.return_value = {

        "status": "success",

        "forecast_days": 7,

        "summary": {

            "configured_districts": 786,

            "districts_with_weather": 786,

            "districts_screened": 786,

            "coverage_percentage": 100,

            "strong_wind_candidates": 0

        },

        "weather": {

            "locations": []

        },

        "screening": {

            "candidates": {

                "flood": [],

                "landslide": [],

                "strong_wind": []

            }

        }

    }

    flood.assess_national_flood.return_value = {

        "status": "success",

        "summary": {

            "flood_screening_candidates": 1,

            "locations_assessed": 1,

            "flood_associated_locations": 1

        },

        "flagged_locations": [

            {

                "location_name": "Test Flood District",

                "state": "Assam",

                "latitude": 26.1,

                "longitude": 91.7,

                "flagged_dates": ["2026-12-17"],

                "highest_flood_class_score": 0.8

            }

        ]

    }

    earthquake.assess_national_earthquakes.return_value = {

        "status": "success",

        "summary": {

            "events_analyzed": 1,

            "events_last_24_hours": 1,

            "maximum_magnitude": 4.5

        },

        "earthquakes": [

            {

                "event_id": "TEST_EQ_001",

                "place": "Test Earthquake",

                "latitude": 30.0,

                "longitude": 78.0,

                "magnitude": 4.5,

                "depth_km": 10.0

            }

        ],

        "source": "USGS"

    }

    cyclone.assess_national_cyclones.return_value = {

        "status": "no_regional_cyclones",

        "summary": {

            "current_regional_cyclones": 0,

            "potentially_exposed_districts": 0

        },

        "regional_cyclones": [],

        "potentially_exposed_districts": [],

        "data_sources": ["GDACS"]

    }

    landslide.assess_national_landslides.return_value = {

        "status": "success",

        "summary": {

            "landslide_screening_candidates": 1,

            "locations_assessed": 1,

            "landslide_associated_locations": 1

        },

        "flagged_locations": [

            {

                "location_name": "Test Landslide District",

                "state": "Kerala",

                "latitude": 10.1,

                "longitude": 77.1,

                "flagged_dates": ["2026-12-17"],

                "highest_landslide_class_score": 0.75

            }

        ]

    }

    return NationalAssessmentService(

        weather=weather,

        flood=flood,

        earthquake=earthquake,

        cyclone=cyclone,

        landslide=landslide

    )


def run_tests():

    print("=" * 65)

    print("DISASTERGUARD AI - UNIFIED NATIONAL TEST")

    print("=" * 65)

    # Test 1: Complete assessment.

    service = create_service()

    result = service.assess_india()

    assert result["status"] == "success"

    assert len(result["services"]) == 5

    print("\n[1] Unified assessment: PASSED")

    # Test 2: Weather fetched once.

    service.weather.run_monitoring.assert_called_once()

    print("[2] Single weather retrieval: PASSED")

    # Test 3: All disaster services executed.

    service.flood.assess_national_flood.assert_called_once()

    service.earthquake\
        .assess_national_earthquakes\
        .assert_called_once()

    service.cyclone\
        .assess_national_cyclones\
        .assert_called_once()

    service.landslide\
        .assess_national_landslides\
        .assert_called_once()

    print("[3] All disaster services: PASSED")

    # Test 4: Summary aggregation.

    summary = result["summary"]

    assert summary["configured_districts"] == 786

    assert summary["flood_associated_locations"] == 1

    assert summary["earthquakes_recorded"] == 1

    assert summary["current_regional_cyclones"] == 0

    assert summary["landslide_associated_locations"] == 1

    print("[4] National summary aggregation: PASSED")

    # Test 5: Map points.

    assert result["map_point_count"] == 3

    assert len(result["map_points"]) == 3

    print("[5] National map points: PASSED")

    # Test 6: Event and outlook separation.

    categories = {

        point["category"]

        for point in result["map_points"]

    }

    assert "recorded_event" in categories

    assert "experimental_outlook" in categories

    print("[6] Event and outlook separation: PASSED")

    # Test 7: Cache-only propagation.

    service.weather.run_monitoring.assert_called_once_with(

        forecast_days=7,

        allow_live_fetch=False

    )

    service.earthquake\
        .assess_national_earthquakes\
        .assert_called_once_with(

            allow_live_fetch=False

        )

    print("[7] Cache-only protection: PASSED")

    # Test 8: Explicit live mode.

    service = create_service()

    service.assess_india(

        forecast_days=7,

        allow_live_fetch=True

    )

    service.weather.run_monitoring.assert_called_once_with(

        forecast_days=7,

        allow_live_fetch=True

    )

    print("[8] Explicit live mode: PASSED")

    # Test 9: Independent provider failure.

    service = create_service()

    service.cyclone\
        .assess_national_cyclones.side_effect = (

            RuntimeError("Simulated GDACS timeout")

        )

    result = service.assess_india()

    assert result["status"] == "partial"

    assert result["service_status"][
        "cyclone"
    ] == "unavailable"

    assert result["service_status"][
        "landslide"
    ] == "success"

    print("[9] Independent provider failure: PASSED")

    # Test 10: Unknown is not zero.

    assert result["summary"][
        "current_regional_cyclones"
    ] is None

    print("[10] Missing data protection: PASSED")

    # Test 11: Weather failure isolation.

    service = create_service()

    service.weather.run_monitoring.side_effect = (

        RuntimeError("Simulated weather failure")

    )

    result = service.assess_india()

    assert result["status"] == "partial"

    assert result["service_status"][
        "earthquake"
    ] == "success"

    assert result["summary"][
        "districts_with_weather"
    ] == 0

    print("[11] Weather failure isolation: PASSED")

    # Test 12: Partial district coverage.

    service = create_service()

    weather = service.weather.run_monitoring.return_value

    weather["summary"]["districts_with_weather"] = 100

    weather["summary"]["districts_screened"] = 100

    weather["summary"]["coverage_percentage"] = 12.72

    result = service.assess_india()

    assert result["status"] == "partial"

    print("[12] Partial district coverage: PASSED")

    # Test 13: All providers unavailable.

    service = create_service()

    for mock_service, method_name in [

        (service.weather, "run_monitoring"),

        (service.flood, "assess_national_flood"),

        (
            service.earthquake,
            "assess_national_earthquakes"
        ),

        (
            service.cyclone,
            "assess_national_cyclones"
        ),

        (
            service.landslide,
            "assess_national_landslides"
        )

    ]:

        getattr(

            mock_service,

            method_name

        ).return_value = {

            "status": "unavailable",

            "summary": None

        }

    result = service.assess_india()

    assert result["status"] == "unavailable"

    print("[13] Complete provider failure: PASSED")

    # Test 14: Concurrent execution protection.

    service = create_service()

    service.lock.acquire()

    try:

        result = service.assess_india()

        assert result["status"] == "busy"

        service.weather.run_monitoring.assert_not_called()

    finally:

        service.lock.release()

    print("[14] Concurrent execution protection: PASSED")

    # Test 15: Invalid forecast days.

    try:

        service.assess_india(forecast_days=10)

        raise AssertionError(
            "Invalid forecast days accepted."
        )

    except ValueError:

        pass

    print("[15] Forecast validation: PASSED")

    # Test 16: Data sources.

    service = create_service()

    result = service.assess_india()

    assert "USGS" in result["data_sources"]

    assert "GDACS" in result["data_sources"]

    print("[16] Data source aggregation: PASSED")

    # Test 17: Scientific limitations.

    assert result[
        "future_earthquake_prediction_available"
    ] is False

    assert result[
        "forecast_accuracy_validated"
    ] is False

    assert result[
        "nationwide_complete_coverage"
    ] is False

    print("[17] Scientific limitations: PASSED")

    # Test 18: JSON compatibility.

    json.dumps(result, allow_nan=False)

    print("[18] JSON compatibility: PASSED")

    print("\n" + "=" * 65)

    print("FINAL TEST SUMMARY")

    print("=" * 65)

    print("Total tests: 18")

    print("Passed: 18")

    print("Failed: 0")

    print("External API requests: 0")

    print(
        "\nALL UNIFIED NATIONAL ASSESSMENT TESTS PASSED"
    )


if __name__ == "__main__":

    with patch(

        "requests.sessions.Session.request",

        side_effect=AssertionError(
            "Unexpected external API request."
        )

    ):

        run_tests()
