
import inspect
import json
import joblib

from backend.utils.config import MODEL_PATHS

from backend.services.landslide_service import (
    landslide_service
)

from backend.services.landslide_forecast_service import (
    landslide_forecast_service
)

from backend.services.landslide_forecast_features import (
    landslide_forecast_features
)

from backend.services.landslide_forecast_prediction import (
    landslide_forecast_prediction
)

from backend.services.national.location_service import (
    district_location_service
)

from backend.services.national.weather_screening_service import (
    weather_screening_service
)

from backend.services.national.national_weather_monitor import (
    national_weather_monitor
)

from backend.services.national.national_cache import (
    national_cache
)


def print_methods(name, service):

    print("\n" + "=" * 65)

    print(name)

    print("=" * 65)

    for method_name, method in inspect.getmembers(
        type(service),
        predicate=inspect.isfunction
    ):

        if method_name.startswith("_"):
            continue

        bound_method = getattr(
            service,
            method_name
        )

        print(
            method_name,
            inspect.signature(bound_method)
        )


def run_tests():

    print("=" * 65)

    print(
        "DISASTERGUARD AI - "
        "NATIONAL LANDSLIDE READINESS"
    )

    print("=" * 65)

    # Test 1: Model availability

    paths = MODEL_PATHS["landslide"]

    assert paths["model"].exists()

    print("\n[1] Landslide model available: PASSED")

    # Test 2: Features availability

    assert paths["features"].exists()

    print("[2] Landslide features available: PASSED")

    model = joblib.load(paths["model"])

    features = list(
        joblib.load(paths["features"])
    )

    print("\nMODEL INFORMATION:")

    print("Model type:", type(model).__name__)

    print("Feature count:", len(features))

    print("Model classes:", model.classes_.tolist())

    print("\nMODEL FEATURES:")

    for index, feature in enumerate(
        features,
        start=1
    ):

        print(f"{index}. {feature}")

    # Test 3: Feature count

    assert len(features) == 22

    assert model.n_features_in_ == 22

    print("\n[3] Model feature count: PASSED")

    # Test 4: Feature order

    assert list(
        model.feature_names_in_
    ) == features

    print("[4] Model feature order: PASSED")

    # Test 5: Classification classes

    assert list(model.classes_) == [0, 1]

    print("[5] Landslide classification classes: PASSED")

    # Test 6: Historical landslide service

    assert callable(
        landslide_service.predict_landslide
    )

    assert callable(
        landslide_service.get_terrain_features
    )

    print("[6] Historical landslide service: PASSED")

    # Test 7: Forecast weather service

    assert landslide_forecast_service is not None

    print("[7] Landslide forecast weather service: PASSED")

    # Test 8: Forecast feature extraction

    assert callable(
        landslide_forecast_features
        .get_forecast_features
    )

    print("[8] Forecast feature extraction: PASSED")

    # Test 9: Forecast prediction

    assert callable(
        landslide_forecast_prediction
        .predict_landslide_forecast
    )

    print("[9] Landslide forecast prediction: PASSED")

    # Test 10: District monitoring dataset

    locations = (
        district_location_service
        .get_locations_by_disaster("landslide")
    )

    assert len(locations) == 786

    print("[10] District monitoring dataset: PASSED")

    # Test 11: National screening service

    assert callable(
        weather_screening_service
        .screen_national_weather
    )

    print("[11] National weather screening: PASSED")

    # Test 12: National cache

    assert callable(national_cache.get)

    assert callable(national_cache.set)

    print("[12] National cache service: PASSED")

    # Display existing service interfaces

    print_methods(
        "LANDSLIDE HISTORICAL SERVICE METHODS",
        landslide_service
    )

    print_methods(
        "LANDSLIDE FORECAST WEATHER METHODS",
        landslide_forecast_service
    )

    print_methods(
        "LANDSLIDE FORECAST FEATURE METHODS",
        landslide_forecast_features
    )

    print_methods(
        "LANDSLIDE FORECAST PREDICTION METHODS",
        landslide_forecast_prediction
    )

    print("\n" + "=" * 65)

    print("FORECAST FEATURE IMPLEMENTATION")

    print("=" * 65)

    print(inspect.getsource(
        landslide_forecast_features
        .get_forecast_features
    ))

    print("\n" + "=" * 65)

    print("FORECAST PREDICTION IMPLEMENTATION")

    print("=" * 65)

    print(inspect.getsource(
        landslide_forecast_prediction
        .predict_landslide_forecast
    ))

    print("\n" + "=" * 65)

    print("TERRAIN FEATURE IMPLEMENTATION")

    print("=" * 65)

    print(inspect.getsource(
        landslide_service.get_terrain_features
    ))

    # Test 13: Cached national weather integration

    print("\nChecking cached national weather...")

    result = national_weather_monitor.run_monitoring(

        forecast_days=7,

        allow_live_fetch=False

    )

    summary = result["summary"]

    screening = result["screening"]

    candidates = screening.get(
        "candidates", {}
    ).get("landslide", [])

    print(
        "Configured districts:",
        summary["configured_districts"]
    )

    print(
        "Districts with weather:",
        summary["districts_with_weather"]
    )

    print(
        "Districts screened:",
        summary["districts_screened"]
    )

    print(
        "Landslide screening candidates:",
        len(candidates)
    )

    assert isinstance(candidates, list)

    print(
        "[13] National screening integration: PASSED"
    )

    if candidates:

        print("\nFIRST LANDSLIDE CANDIDATE:")

        print(json.dumps(
            candidates[0],
            indent=4
        ))

    else:

        print(
            "\nNo landslide candidates available "
            "from the current weather cache."
        )

    # Test 14: JSON compatibility

    json.dumps(candidates, allow_nan=False)

    print("[14] JSON compatibility: PASSED")

    print("\n" + "=" * 65)

    print("FINAL READINESS SUMMARY")

    print("=" * 65)

    print("Total tests: 14")

    print("Passed: 14")

    print("Failed: 0")

    print("Model features: 22")

    print("Configured districts: 786")

    print("External API requests: 0")

    print(
        "\nALL NATIONAL LANDSLIDE "
        "READINESS TESTS PASSED"
    )


if __name__ == "__main__":

    run_tests()

