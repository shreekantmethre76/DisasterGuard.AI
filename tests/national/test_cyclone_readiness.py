
import inspect
import json
import joblib
import requests
import shapely

from pathlib import Path

from backend.services.cyclone_service import (
    cyclone_service
)

from backend.services.cyclone_forecast_service import (
    cyclone_forecast_service
)

from backend.services.cyclone_track_analysis import (
    cyclone_track_analysis
)

from backend.services.national.location_service import (
    district_location_service
)


BASE_DIR = Path(__file__).resolve().parents[2]


def print_service_methods(name, service):

    print("\n" + "=" * 65)

    print(name)

    print("=" * 65)

    for method_name, method in inspect.getmembers(
        type(service),
        predicate=inspect.isfunction
    ):

        if method_name.startswith("_"):
            continue

        print(
            method_name,
            inspect.signature(
                getattr(service, method_name)
            )
        )


def run_tests():

    print("=" * 65)

    print("DISASTERGUARD AI - NATIONAL CYCLONE READINESS")

    print("=" * 65)

    model_path = (
        BASE_DIR
        / "models"
        / "cyclone"
        / "cyclone_xgboost.pkl"
    )

    features_path = (
        BASE_DIR
        / "models"
        / "cyclone"
        / "cyclone_features.pkl"
    )

    # Test 1: Model availability

    assert model_path.exists()

    print("\n[1] Cyclone model available: PASSED")

    # Test 2: Feature availability

    assert features_path.exists()

    print("[2] Cyclone features available: PASSED")

    model = joblib.load(model_path)

    features = list(
        joblib.load(features_path)
    )

    print("\nMODEL INFORMATION:")

    print("Model type:", type(model).__name__)

    print("Model features:", features)

    print("Feature count:", model.n_features_in_)

    print("Model classes:", model.classes_.tolist())

    # Test 3: Feature order

    expected_features = [

        "LAT",

        "LON",

        "SEASON",

        "month",

        "hour",

        "previous_wind",

        "previous_pressure",

        "wind_two_steps_ago",

        "previous_wind_change"

    ]

    assert features == expected_features

    print("\n[3] Model feature order: PASSED")

    # Test 4: Feature count

    assert model.n_features_in_ == 9

    print("[4] Model feature count: PASSED")

    # Test 5: Classification categories

    assert set(
        model.classes_.tolist()
    ) == {0, 1, 2, 3}

    print("[5] Cyclone classification classes: PASSED")

    # Test 6: Historical cyclone service

    assert callable(
        cyclone_service.predict_cyclone
    )

    assert callable(
        cyclone_service.analyze_cyclone
    )

    print("[6] Historical cyclone service: PASSED")

    # Test 7: Live cyclone service

    assert callable(
        cyclone_forecast_service.assess_location
    )

    print("[7] Live cyclone service: PASSED")

    # Test 8: Cyclone track analysis

    assert callable(
        cyclone_track_analysis.assess_location
    )

    print("[8] Cyclone track analysis: PASSED")

    # Test 9: Geometry library

    print("\nShapely version:", shapely.__version__)

    from shapely.geometry import Point, LineString

    point = Point(85, 15)

    track = LineString([
        (85, 10),
        (85, 20)
    ])

    assert point.distance(track) == 0

    print("[9] Geometry analysis: PASSED")

    # Test 10: District monitoring dataset

    locations = (
        district_location_service.get_all_locations()
    )

    assert len(locations) == 786

    print("[10] District monitoring dataset: PASSED")

    # Print existing service methods

    print_service_methods(

        "LIVE CYCLONE SERVICE METHODS",

        cyclone_forecast_service

    )

    print_service_methods(

        "CYCLONE TRACK ANALYSIS METHODS",

        cyclone_track_analysis

    )

    print("\nLIVE CYCLONE ASSESSMENT IMPLEMENTATION:")

    print(

        inspect.getsource(

            cyclone_forecast_service.assess_location

        )

    )

    print("\nTRACK ANALYSIS IMPLEMENTATION:")

    print(

        inspect.getsource(

            cyclone_track_analysis.assess_location

        )

    )

    # Test 11: Live GDACS connectivity

    print("\nRetrieving GDACS cyclone feed...")

    url = (

        "https://www.gdacs.org/gdacsapi/api/"

        "Events/geteventlist/SEARCH"

    )

    params = {

        "eventlist": "TC",

        "fromDate": (
            __import__("datetime").datetime.now(
                __import__("datetime").timezone.utc
            )
            - __import__("datetime").timedelta(days=30)
        ).strftime("%Y-%m-%d")

    }

    response = requests.get(

        url,

        params=params,

        timeout=(10, 30)

    )

    response.raise_for_status()

    data = response.json()

    assert isinstance(data, dict)

    assert isinstance(
        data.get("features"), list
    )

    print("[11] GDACS API connectivity: PASSED")

    features = data["features"]

    print("\nGDACS RESPONSE SUMMARY:")

    print("Response keys:", list(data.keys()))

    print("Records returned:", len(features))

    if features:

        print("\nFIRST CYCLONE RECORD:")

        print(json.dumps(

            features[0],

            indent=4

        ))

    # Test 12: JSON compatibility

    json.dumps(data, allow_nan=False)

    print("\n[12] JSON compatibility: PASSED")

    print("\n" + "=" * 65)

    print("TEST SUMMARY")

    print("=" * 65)

    print("Total tests: 12")

    print("Passed: 12")

    print("Failed: 0")

    print("External API requests: 1")

    print("\nALL CYCLONE READINESS TESTS PASSED")


if __name__ == "__main__":

    run_tests()
