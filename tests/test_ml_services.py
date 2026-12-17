
import sys
import time
import pytest
from pathlib import Path

# Add project root to Python path
sys.path.insert(
    0, str(Path(__file__).resolve().parents[1])
)

from backend.services.model_loader import model_loader
from backend.services.flood_service import flood_service
from backend.services.earthquake_service import earthquake_service
from backend.services.cyclone_service import cyclone_service
from backend.services.landslide_service import landslide_service



@pytest.fixture(scope="module", autouse=True)
def initialize_ml_models():
    model_loader.load_all_models()

    status = model_loader.get_model_status()

    assert len(status) == 4
    assert all(item["loaded"] for item in status.values())


def test_flood():

    result = flood_service.predict_flood(
        latitude=12.4213,
        longitude=76.6931
    )

    assert len(result["input_features"]) == 4
    assert result["prediction"]["class"] in [0, 1]

    print("Data date:", result["data_date"])
    print("Prediction:", result["prediction"]["label"])
    print("Features: 4")


def test_earthquake():

    result = earthquake_service.analyze_recent_earthquakes(
        latitude=30.3165,
        longitude=78.0322,
        radius_km=1000,
        past_days=30,
        min_magnitude=2.5,
        limit=10
    )

    summary = result["summary"]

    assert summary["events_analyzed"] > 0

    for event in result["earthquakes"]:
        assert len(event["input_features"]) == 6
        assert event["prediction"]["class"] in [0, 1, 2, 3]

    print("Events analyzed:", summary["events_analyzed"])
    print("Sample accuracy:", summary["sample_accuracy"])
    print("Features: 6")


def test_cyclone():

    result = cyclone_service.analyze_cyclone(
        "2025331N06083"
    )

    assert result["status"] == "completed"
    assert result["live_data"] is False
    assert result["summary"]["observations_analyzed"] > 0

    for observation in result["observations"]:
        assert len(observation["input_features"]) == 9
        assert observation["prediction"]["class"] in [0, 1, 2, 3]

    print("Cyclone:", result["name"])
    print(
        "Observations analyzed:",
        result["summary"]["observations_analyzed"]
    )
    print("Features: 9")
    print("Live data:", result["live_data"])


def test_landslide():

    result = landslide_service.predict_landslide(
        latitude=27.4459,
        longitude=88.6193,
        analysis_date="2007-04-11"
    )

    assert result["feature_count"] == 22
    assert len(result["input_features"]) == 22
    assert result["prediction"]["class"] in [0, 1]
    assert result["live_data"] is False

    print("Analysis date:", result["analysis_date"])
    print("Prediction:", result["prediction"]["label"])
    print("Features: 22")


def run_all_tests():

    print("=" * 60)
    print("DISASTERGUARD AI - ML BACKEND INTEGRATION TEST")
    print("=" * 60)

    model_loader.load_all_models()

    tests = {
        "Flood": test_flood,
        "Earthquake": test_earthquake,
        "Cyclone": test_cyclone,
        "Landslide": test_landslide
    }

    results = {}

    for name, test_function in tests.items():

        print("\n" + "=" * 50)
        print(f"TESTING {name.upper()} SERVICE")
        print("=" * 50)

        start_time = time.perf_counter()

        try:

            test_function()

            results[name] = "PASSED"

            print("Status: PASSED")

        except Exception as error:

            results[name] = "FAILED"

            print("Status: FAILED")
            print("Error:", str(error))

        elapsed = time.perf_counter() - start_time

        print(f"Execution time: {elapsed:.2f} seconds")

    print("\n" + "=" * 60)
    print("FINAL INTEGRATION TEST SUMMARY")
    print("=" * 60)

    for name, status in results.items():
        print(f"{name:15} : {status}")

    passed = sum(
        status == "PASSED"
        for status in results.values()
    )

    print("\nTotal services:", len(tests))
    print("Passed:", passed)
    print("Failed:", len(tests) - passed)

    if passed == len(tests):

        print("\nALL ML BACKEND INTEGRATION TESTS PASSED!")
        return 0

    print("\nSOME SERVICES REQUIRE INVESTIGATION!")
    return 1


if __name__ == "__main__":
    sys.exit(run_all_tests())
