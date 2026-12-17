
import json

from datetime import datetime, timezone, date, timedelta

from unittest.mock import Mock

from backend.services.national.national_flood_service import (
    NationalFloodService
)


def create_service():

    model = Mock()

    river_service = Mock()

    cache = Mock()

    cache.get.return_value = None

    budget = Mock()

    budget.reserve_request.return_value = {
        "allowed": True
    }

    budget.get_usage.return_value = {

        "daily_location_limit": 100,

        "locations_used": 0,

        "remaining_locations": 100

    }

    service = NationalFloodService(

        model_service=model,

        river_service=river_service,

        cache=cache,

        budget=budget

    )

    service.request_interval = 0

    return service, model, river_service, cache, budget


def create_data():

    today = date.fromisoformat(
        NationalFloodService.today()
    )

    dates = [

        (today + timedelta(days=i)).isoformat()

        for i in range(7)

    ]

    location = {

        "location_id": "TEST001",

        "location_name": "Test District",

        "state": "Karnataka",

        "latitude": 12.97,

        "longitude": 77.59,

        "weather_fetched_at":
            datetime.now(timezone.utc).isoformat(),

        "daily_forecast": [

            {

                "date": day,

                "precipitation_mm": 80.0,

                "rainfall_mm": 80.0

            }

            for day in dates

        ]

    }

    candidate = {

        "location_id": "TEST001",

        "location_name": "Test District",

        "state": "Karnataka",

        "screening_index": 2.4,

        "screening_reasons": [

            "Simulated heavy rainfall"

        ]

    }

    river = {

        "dates": dates,

        "river_discharge": [500.0] * 7,

        "units": {

            "river_discharge": "m³/s"

        },

        "river_grid_location": {

            "latitude": 12.97,

            "longitude": 77.59

        }

    }

    national = {

        "status": "success",

        "forecast_days": 7,

        "weather": {

            "locations": [location]

        },

        "screening": {

            "summary": {

                "locations_screened": 1,

                "coverage_percentage": 100.0

            },

            "candidates": {

                "flood": [candidate]

            }

        }

    }

    return location, candidate, river, national


def run_tests():

    print("=" * 65)

    print("DISASTERGUARD AI - NATIONAL FLOOD TEST")

    print("=" * 65)

    service, model, river_api, cache, budget = (
        create_service()
    )

    location, candidate, river, national = (
        create_data()
    )

    model.predict.return_value = {

        "predicted_class": 1,

        "model_score": 0.85,

        "class_scores": {

            "0": 0.15,

            "1": 0.85

        }

    }

    # Test 1: River validation

    assert service.validate_river_forecast(river)

    print("\n[1] River data validation: PASSED")

    # Test 2: Daily predictions

    result = service.predict_location(

        location,

        candidate,

        river,

        "cached"

    )

    assert result["forecast_days_analyzed"] == 7

    assert model.predict.call_count == 7

    print("[2] Seven-day predictions: PASSED")

    # Test 3: Feature compatibility

    disaster, features = model.predict.call_args.args

    assert disaster == "flood"

    assert list(features.keys()) == [

        "precipitation_sum",

        "river_discharge",

        "latitude",

        "longitude"

    ]

    print("[3] Model feature compatibility: PASSED")

    # Test 4: Flagged dates

    assert result["flood_associated_days"] == 7

    assert len(result["flagged_dates"]) == 7

    print("[4] Flood-associated dates: PASSED")

    # Test 5: Negative classification

    model.predict.return_value = {

        "predicted_class": 0,

        "model_score": 0.90,

        "class_scores": {

            "0": 0.90,

            "1": 0.10

        }

    }

    result = service.predict_location(

        location,

        candidate,

        river,

        "cached"

    )

    assert result["flood_associated_days"] == 0

    print("[5] Background classification: PASSED")

    # Test 6: Missing river discharge

    incomplete = dict(river)

    incomplete["river_discharge"] = [

        None, 500, 500, 500, 500, 500, 500

    ]

    result = service.predict_location(

        location,

        candidate,

        incomplete,

        "cached"

    )

    assert result["forecast_days_analyzed"] == 6

    assert len(result["skipped_dates"]) == 1

    assert result["assessment_status"] == "partial"

    print("[6] Missing data handling: PASSED")

    # Test 7: Invalid units

    invalid = dict(river)

    invalid["units"] = {

        "river_discharge": "mm"

    }

    try:

        service.validate_river_forecast(invalid)

    except ValueError:

        pass

    else:

        raise AssertionError(
            "Invalid units accepted."
        )

    print("[7] River unit validation: PASSED")

    # Test 8: Cache-only protection

    try:

        service.get_river_data(

            location,

            7,

            allow_live_fetch=False

        )

    except RuntimeError:

        pass

    else:

        raise AssertionError(
            "Missing cache accepted."
        )

    river_api.get_river_forecast.assert_not_called()

    budget.reserve_request.assert_not_called()

    print("[8] Cache-only protection: PASSED")

    # Test 9: Cached river reuse

    cache.get.return_value = {

        "data": river

    }

    data, retrieval = service.get_river_data(

        location,

        7,

        allow_live_fetch=False

    )

    assert retrieval == "cached"

    assert data == river

    river_api.get_river_forecast.assert_not_called()

    print("[9] River cache reuse: PASSED")

    # Test 10: National assessment

    result = service.assess_national_flood(

        national,

        allow_live_fetch=False

    )

    assert result["status"] == "success"

    assert result["summary"]["locations_assessed"] == 1

    assert result["summary"][
        "daily_predictions_generated"
    ] == 7

    assert result["ml_used"] is True

    print("[10] National assessment: PASSED")

    # Test 11: No rainfall candidates

    national["screening"]["candidates"]["flood"] = []

    result = service.assess_national_flood(national)

    assert result["status"] == "no_screening_candidates"

    assert result["ml_used"] is False

    print("[11] No candidate handling: PASSED")

    # Test 12: Unavailable weather

    national["status"] = "failed"

    national["weather"]["locations"] = []

    national["screening"]["summary"] = {

        "locations_screened": 0,

        "coverage_percentage": 0.0

    }

    result = service.assess_national_flood(national)

    assert result["status"] == "unavailable"

    assert result["ml_used"] is False

    print("[12] Unavailable weather protection: PASSED")

    # Test 13: API budget protection

    cache.get.return_value = None

    budget.reserve_request.return_value = {

        "allowed": False

    }

    try:

        service.get_river_data(

            location,

            7,

            allow_live_fetch=True

        )

    except RuntimeError:

        pass

    else:

        raise AssertionError(
            "API budget exceeded."
        )

    river_api.get_river_forecast.assert_not_called()

    print("[13] API budget protection: PASSED")

    # Test 14: JSON compatibility

    json.dumps(result, allow_nan=False)

    print("[14] JSON compatibility: PASSED")

    print("\n" + "=" * 65)

    print("TEST SUMMARY")

    print("=" * 65)

    print("Total tests: 14")

    print("Passed: 14")

    print("Failed: 0")

    print("External API requests: 0")

    print("\nALL NATIONAL FLOOD TESTS PASSED")


if __name__ == "__main__":

    run_tests()
