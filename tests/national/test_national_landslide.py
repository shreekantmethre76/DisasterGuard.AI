
import json
import requests

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from unittest.mock import Mock, patch

from backend.services.national.national_landslide_service import (
    NationalLandslideService
)


def create_prediction(
    forecast_days=7,
    predicted_class=1
):

    today = datetime.now(
        ZoneInfo("Asia/Kolkata")
    ).date()

    daily = []

    for index in range(forecast_days):

        date = today + timedelta(days=index)

        daily.append({

            "assessment_date":
                date.isoformat(),

            "weather_start_date":
                (
                    date - timedelta(days=15)
                ).isoformat(),

            "weather_end_date":
                (
                    date - timedelta(days=1)
                ).isoformat(),

            "rainfall_1d_mm": 60.0,

            "rainfall_3d_mm": 120.0,

            "rainfall_7d_mm": 200.0,

            "rainfall_15d_mm": 300.0,

            "estimated_soil_moisture_7d": 0.35,

            "predicted_class": predicted_class,

            "prediction_label": (
                "Landslide-associated"
                if predicted_class == 1
                else "Background-like"
            ),

            "model_score": 0.8,

            "landslide_class_score": (
                0.8 if predicted_class == 1 else 0.2
            ),

            "feature_count": 22,

            "input_features": {

                f"test_feature_{number}": 1.0

                for number in range(22)

            }

        })

    return {

        "disaster": "landslide",

        "forecast_start_date":
            daily[0]["assessment_date"],

        "forecast_end_date":
            daily[-1]["assessment_date"],

        "terrain_features": {

            "elevation_m": 1500.0,

            "slope_degree": 20.0,

            "elevation_std_m": 100.0,

            "local_relief_m": 250.0

        },

        "summary": {

            "forecast_days_requested":
                forecast_days,

            "forecast_days_analyzed":
                forecast_days

        },

        "daily_predictions": daily,

        "soil_moisture_method":
            "Simulated test soil moisture",

        "data_sources": [

            "Open-Meteo Weather Forecast API",

            "Open-Meteo Elevation API"

        ],

        "source_compatibility_validated":
            False,

        "forecast_accuracy_validated":
            False,

        "experimental": True

    }


def create_national_result(
    location_count=2,
    candidate_count=2
):

    today = datetime.now(
        ZoneInfo("Asia/Kolkata")
    ).date()

    locations = []

    candidates = []

    for index in range(location_count):

        location = {

            "location_id":
                f"TEST{index + 1:03d}",

            "location_name":
                f"Test District {index + 1}",

            "state":
                "Uttarakhand",

            "latitude":
                30.0 + index * 0.1,

            "longitude":
                78.0 + index * 0.1,

            "cache_age_hours":
                1.0,

            "daily_forecast": [

                {

                    "date": (
                        today + timedelta(days=day)
                    ).isoformat(),

                    "rainfall_mm": 60.0

                }

                for day in range(7)

            ]

        }

        locations.append(location)

        if index < candidate_count:

            candidates.append({

                "location_id":
                    location["location_id"],

                "location_name":
                    location["location_name"],

                "state":
                    location["state"],

                "screening_index":
                    float(index + 1),

                "screening_reasons": [

                    "Simulated rainfall screening"

                ],

                "flagged_dates": [

                    today.isoformat()

                ]

            })

    return {

        "forecast_days": 7,

        "summary": {

            "configured_districts": 786,

            "districts_screened":
                location_count,

            "coverage_percentage":
                location_count / 786 * 100

        },

        "weather": {

            "locations": locations

        },

        "screening": {

            "candidates": {

                "landslide": candidates

            }

        }

    }


def create_service():

    predictor = Mock()

    cache = Mock()

    budget = Mock()

    cache.get.return_value = None

    predictor.predict_landslide_forecast.return_value = (
        create_prediction()
    )

    budget.reserve_request.return_value = {

        "allowed": True

    }

    budget.get_usage.return_value = {

        "daily_location_limit": 100,

        "locations_used": 0,

        "remaining_locations": 100

    }

    service = NationalLandslideService(

        prediction_service=predictor,

        cache=cache,

        budget=budget

    )

    # Avoid waiting during simulated tests.

    service.wait_for_request_interval = Mock()

    return service


def run_tests():

    print("=" * 65)

    print(
        "DISASTERGUARD AI - NATIONAL LANDSLIDE TEST"
    )

    print("=" * 65)

    # Test 1: Prediction validation

    service = create_service()

    assert service.validate_prediction(

        create_prediction(),

        7

    )

    print("\n[1] Prediction validation: PASSED")

    # Test 2: Invalid feature count

    prediction = create_prediction()

    prediction["daily_predictions"][0][
        "feature_count"
    ] = 21

    try:

        service.validate_prediction(
            prediction, 7
        )

        raise AssertionError(
            "Invalid feature count accepted."
        )

    except ValueError:

        pass

    print("[2] Feature count protection: PASSED")

    # Test 3: Invalid model score

    prediction = create_prediction()

    prediction["daily_predictions"][0][
        "landslide_class_score"
    ] = 1.5

    try:

        service.validate_prediction(
            prediction, 7
        )

        raise AssertionError(
            "Invalid score accepted."
        )

    except ValueError:

        pass

    print("[3] Model score validation: PASSED")

    # Test 4: Rolling weather window

    prediction = create_prediction()

    prediction["daily_predictions"][0][
        "weather_end_date"
    ] = prediction["forecast_start_date"]

    try:

        service.validate_prediction(
            prediction, 7
        )

        raise AssertionError(
            "Invalid weather window accepted."
        )

    except ValueError:

        pass

    print("[4] Rolling weather window: PASSED")

    # Test 5: Full national assessment

    service = create_service()

    result = service.assess_national_landslides(

        create_national_result(),

        allow_live_fetch=True

    )

    assert result["status"] == "success"

    assert result["summary"][
        "locations_assessed"
    ] == 2

    assert result["summary"][
        "daily_predictions_generated"
    ] == 14

    print("[5] Full national assessment: PASSED")

    # Test 6: Flagged locations

    assert result["summary"][
        "landslide_associated_locations"
    ] == 2

    assert len(
        result["flagged_locations"]
    ) == 2

    assert result["flagged_locations"][0][
        "confirmed_disaster"
    ] is False

    print("[6] Flagged location detection: PASSED")

    # Test 7: Candidate limit

    service = create_service()

    service.max_candidates = 1

    result = service.assess_national_landslides(

        create_national_result(),

        allow_live_fetch=True

    )

    assert result["summary"][
        "selected_candidates"
    ] == 1

    assert result["summary"][
        "unselected_candidates"
    ] == 1

    assert result["assessments"][0][
        "location_id"
    ] == "TEST002"

    print("[7] Candidate prioritization: PASSED")

    # Test 8: Budget reservation

    service.budget.reserve_request.assert_called_once_with(

        1,

        provider=service.PROVIDER

    )

    print("[8] API budget reservation: PASSED")

    # Test 9: Budget exhausted

    service = create_service()

    service.budget.reserve_request.return_value = {

        "allowed": False

    }

    result = service.assess_national_landslides(

        create_national_result(),

        allow_live_fetch=True

    )

    assert result["status"] == "failed"

    service.prediction_service\
        .predict_landslide_forecast\
        .assert_not_called()

    print("[9] Budget exhaustion protection: PASSED")

    # Test 10: Cache-only protection

    service = create_service()

    result = service.assess_national_landslides(

        create_national_result(),

        allow_live_fetch=False

    )

    assert result["status"] == "failed"

    service.prediction_service\
        .predict_landslide_forecast\
        .assert_not_called()

    service.budget.reserve_request.assert_not_called()

    print("[10] Cache-only protection: PASSED")

    # Test 11: Cache reuse

    service = create_service()

    service.cache.get.return_value = {

        "data": create_prediction()

    }

    result = service.assess_national_landslides(

        create_national_result(),

        allow_live_fetch=False

    )

    assert result["status"] == "success"

    assert result["summary"][
        "cached_locations"
    ] == 2

    service.prediction_service\
        .predict_landslide_forecast\
        .assert_not_called()

    service.budget.reserve_request.assert_not_called()

    print("[11] Cache reuse: PASSED")

    # Test 12: No weather coverage

    service = create_service()

    result = service.assess_national_landslides(

        create_national_result(

            location_count=0,

            candidate_count=0

        ),

        allow_live_fetch=False

    )

    assert result["status"] == "unavailable"

    assert result["ml_used"] is False

    print("[12] Missing weather handling: PASSED")

    # Test 13: No screening candidates

    service = create_service()

    result = service.assess_national_landslides(

        create_national_result(

            location_count=2,

            candidate_count=0

        ),

        allow_live_fetch=True

    )

    assert result["status"] == (
        "no_screening_candidates"
    )

    service.prediction_service\
        .predict_landslide_forecast\
        .assert_not_called()

    print("[13] No candidate handling: PASSED")

    # Test 14: Provider failure

    service = create_service()

    service.prediction_service\
        .predict_landslide_forecast.side_effect = (

            requests.exceptions.Timeout(
                "Simulated provider timeout"
            )

        )

    result = service.assess_national_landslides(

        create_national_result(),

        allow_live_fetch=True

    )

    assert result["provider_stopped"] is True

    assert result["status"] == "failed"

    assert service.prediction_service\
        .predict_landslide_forecast.call_count == 1

    print("[14] Provider failure protection: PASSED")

    # Test 15: Partial assessment

    service = create_service()

    service.prediction_service\
        .predict_landslide_forecast.side_effect = [

            create_prediction(),

            ValueError(
                "Simulated missing terrain data"
            )

        ]

    result = service.assess_national_landslides(

        create_national_result(),

        allow_live_fetch=True

    )

    assert result["status"] == "partial"

    assert result["summary"][
        "locations_assessed"
    ] == 1

    assert result["summary"][
        "locations_failed"
    ] == 1

    print("[15] Partial assessment handling: PASSED")

    # Test 16: Outdated weather

    service = create_service()

    national_result = create_national_result()

    national_result["weather"]["locations"][0][
        "cache_age_hours"
    ] = service.cache_hours + 1

    result = service.assess_national_landslides(

        national_result,

        allow_live_fetch=True

    )

    assert result["status"] == "partial"

    assert result["summary"][
        "locations_failed"
    ] == 1

    print("[16] Outdated weather protection: PASSED")

    # Test 17: Background classification

    service = create_service()

    service.prediction_service\
        .predict_landslide_forecast.return_value = (

            create_prediction(
                predicted_class=0
            )

        )

    result = service.assess_national_landslides(

        create_national_result(),

        allow_live_fetch=True

    )

    assert result["status"] == "success"

    assert result["flagged_locations"] == []

    assert result["ml_used"] is True

    print("[17] Background classification: PASSED")

    # Test 18: JSON compatibility

    json.dumps(
        result,
        allow_nan=False
    )

    print("[18] JSON compatibility: PASSED")

    # Test 19: Experimental assessment protection

    assert result["experimental"] is True

    assert result[
        "forecast_accuracy_validated"
    ] is False

    assert result[
        "source_compatibility_validated"
    ] is False

    assert result[
        "nationwide_complete_coverage"
    ] is False

    print("[19] Experimental assessment protection: PASSED")

    # Test 20: Compact response

    assert "input_features" not in (

        result["assessments"][0][
            "daily_predictions"
        ][0]

    )

    print("[20] Compact response structure: PASSED")

    print("\n" + "=" * 65)

    print("FINAL TEST SUMMARY")

    print("=" * 65)

    print("Total tests: 20")

    print("Passed: 20")

    print("Failed: 0")

    print("External API requests: 0")

    print(
        "\nALL NATIONAL LANDSLIDE TESTS PASSED"
    )


if __name__ == "__main__":

    with patch(
        "requests.sessions.Session.request",
        side_effect=AssertionError(
            "Unexpected external API request."
        )
    ):

        run_tests()
