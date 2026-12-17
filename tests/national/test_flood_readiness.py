
import json
import inspect
import joblib

from pathlib import Path

from backend.services.flood_forecast_service import (
    flood_forecast_service
)

from backend.services.national.national_weather_monitor import (
    national_weather_monitor
)


BASE_DIR = Path(__file__).resolve().parents[2]


def run_tests():

    print("=" * 65)
    print("DISASTERGUARD AI - NATIONAL FLOOD READINESS")
    print("=" * 65)

    model_path = (
        BASE_DIR
        / "models"
        / "flood"
        / "flood_xgboost.pkl"
    )

    features_path = (
        BASE_DIR
        / "models"
        / "flood"
        / "flood_features.pkl"
    )

    # Test 1: Model availability

    assert model_path.exists()

    print("\n[1] Flood model available: PASSED")

    # Test 2: Feature availability

    assert features_path.exists()

    print("[2] Flood features available: PASSED")

    model = joblib.load(model_path)

    features = list(joblib.load(features_path))

    print("\nMODEL INFORMATION:")

    print("Model type:", type(model).__name__)

    print("Model features:", features)

    print("Number of features:", model.n_features_in_)

    print("Model classes:", model.classes_.tolist())

    # Test 3: Required features

    expected_features = [

        "precipitation_sum",

        "river_discharge",

        "latitude",

        "longitude"

    ]

    assert features == expected_features

    print("\n[3] Feature order: PASSED")

    # Test 4: Model feature count

    assert model.n_features_in_ == len(features)

    print("[4] Model feature count: PASSED")

    # Test 5: Model classes

    assert set(model.classes_.tolist()) == {0, 1}

    print("[5] Binary flood classification: PASSED")

    # Test 6: River forecast service

    assert callable(
        flood_forecast_service.get_river_forecast
    )

    print("[6] River forecast service: PASSED")

    print("\nRIVER FORECAST METHOD:")

    print(
        inspect.signature(
            flood_forecast_service.get_river_forecast
        )
    )

    print("\nRIVER FORECAST IMPLEMENTATION:")

    print(
        inspect.getsource(
            flood_forecast_service.get_river_forecast
        )
    )

    # Test 7: Existing flood forecast method

    assert callable(
        flood_forecast_service.predict_flood_forecast
    )

    print("[7] Flood forecast service: PASSED")

    # Test 8: National weather integration

    result = national_weather_monitor.run_monitoring(

        forecast_days=7,

        allow_live_fetch=False

    )

    assert result["summary"][
        "configured_districts"
    ] == 786

    print("[8] National monitoring integration: PASSED")

    # Test 9: Flood candidate structure

    assert "flood" in result["selected_candidates"]

    assert isinstance(

        result["selected_candidates"]["flood"],

        list

    )

    print("[9] Flood candidate structure: PASSED")

    # Test 10: Cache-only protection

    assert result["summary"][
        "external_batch_requests"
    ] == 0

    print("[10] Cache-only protection: PASSED")

    print("\nNATIONAL WEATHER SUMMARY:")

    print(json.dumps(

        result["summary"],

        indent=4

    ))

    print("\nFLOOD SCREENING THRESHOLDS:")

    print(json.dumps(

        result["screening"]["thresholds"],

        indent=4

    ))

    print("\n" + "=" * 65)

    print("TEST SUMMARY")

    print("=" * 65)

    print("Total tests: 10")

    print("Passed: 10")

    print("Failed: 0")

    print("External API requests: 0")

    print("\nALL FLOOD READINESS TESTS PASSED")


if __name__ == "__main__":

    run_tests()
