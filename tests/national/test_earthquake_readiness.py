
import json
import joblib
import requests
import inspect

from pathlib import Path
from datetime import datetime, timezone, timedelta

from backend.services.earthquake_service import (
    earthquake_service
)

from backend.services.earthquake_regional_service import (
    earthquake_regional_service
)


BASE_DIR = Path(__file__).resolve().parents[2]

USGS_API_URL = (
    "https://earthquake.usgs.gov/fdsnws/event/1/query"
)


def run_tests():

    print("=" * 65)
    print("DISASTERGUARD AI - NATIONAL EARTHQUAKE READINESS")
    print("=" * 65)

    model_path = (
        BASE_DIR
        / "models"
        / "earthquake"
        / "earthquake_xgboost.pkl"
    )

    features_path = (
        BASE_DIR
        / "models"
        / "earthquake"
        / "earthquake_features.pkl"
    )

    # Test 1: Model availability

    assert model_path.exists()

    print("\n[1] Earthquake model available: PASSED")

    # Test 2: Feature availability

    assert features_path.exists()

    print("[2] Earthquake features available: PASSED")

    model = joblib.load(model_path)

    features = list(joblib.load(features_path))

    print("\nMODEL INFORMATION:")

    print("Model type:", type(model).__name__)

    print("Features:", features)

    print("Feature count:", model.n_features_in_)

    print("Model classes:", model.classes_.tolist())

    # Test 3: Feature order

    expected_features = [
        "latitude",
        "longitude",
        "depth_km",
        "year",
        "month",
        "hour"
    ]

    assert features == expected_features

    print("\n[3] Feature order: PASSED")

    # Test 4: Feature count

    assert model.n_features_in_ == 6

    print("[4] Model feature count: PASSED")

    # Test 5: Model classes

    assert set(model.classes_.tolist()) == {0, 1, 2, 3}

    print("[5] Magnitude classification: PASSED")

    # Test 6: Existing earthquake service

    assert callable(
        earthquake_service.get_recent_earthquakes
    )

    assert callable(
        earthquake_service.predict_earthquake
    )

    print("[6] Earthquake service: PASSED")

    # Test 7: Regional earthquake service

    assert callable(
        earthquake_regional_service.assess_location
    )

    print("[7] Regional earthquake service: PASSED")

    print("\nEARTHQUAKE PREDICTION IMPLEMENTATION:")

    print(
        inspect.getsource(
            earthquake_service.predict_earthquake
        )
    )

    print("\nEARTHQUAKE FEATURE IMPLEMENTATION:")

    print(
        inspect.getsource(
            earthquake_service.extract_features
        )
    )

    # Prepare national USGS query

    now = datetime.now(timezone.utc)

    start_time = now - timedelta(days=30)

    params = {
        "format": "geojson",
        "starttime": start_time.isoformat(),
        "endtime": now.isoformat(),
        "minlatitude": 6,
        "maxlatitude": 38,
        "minlongitude": 68,
        "maxlongitude": 98,
        "minmagnitude": 2.5,
        "eventtype": "earthquake",
        "orderby": "time",
        "limit": 2000
    }

    print("\nNATIONAL QUERY PARAMETERS:")

    print(json.dumps(params, indent=4))

    print("\nRetrieving real earthquake records...")

    response = requests.get(
        USGS_API_URL,
        params=params,
        timeout=30
    )

    response.raise_for_status()

    data = response.json()

    # Test 8: API response

    assert data["type"] == "FeatureCollection"

    assert isinstance(data["features"], list)

    print("\n[8] USGS national API response: PASSED")

    events = data["features"]

    # Test 9: Event count

    assert len(events) <= 2000

    print("[9] Event limit protection: PASSED")

    # Test 10: Event structure and coordinates

    for event in events:

        assert "id" in event

        assert "properties" in event

        assert event["geometry"]["type"] == "Point"

        longitude, latitude, depth = (
            event["geometry"]["coordinates"]
        )

        assert 6 <= latitude <= 38

        assert 68 <= longitude <= 98

    print("[10] Earthquake event structure: PASSED")

    print("\nNATIONAL EARTHQUAKE DATA SUMMARY:")

    print("Monitoring period: Last 30 days")

    print("Minimum magnitude: 2.5")

    print("Earthquake records returned:", len(events))

    print("Event limit reached:", len(events) == 2000)

    valid_events = [
        event
        for event in events
        if event["properties"].get("mag") is not None
    ]

    if valid_events:

        strongest = max(
            valid_events,
            key=lambda event: event["properties"]["mag"]
        )

        print(
            "Strongest earthquake:",
            strongest["properties"]["mag"]
        )

        print(
            "Strongest earthquake location:",
            strongest["properties"]["place"]
        )

    recent_events = [
        event
        for event in events
        if event["properties"].get("time") is not None
        and event["properties"]["time"]
        >= (now - timedelta(hours=24)).timestamp() * 1000
    ]

    print(
        "Earthquakes in last 24 hours:",
        len(recent_events)
    )

    print("\nLATEST FIVE EARTHQUAKES:")

    print("-" * 65)

    for event in events[:5]:

        properties = event["properties"]

        longitude, latitude, depth = (
            event["geometry"]["coordinates"]
        )

        event_time = datetime.fromtimestamp(
            properties["time"] / 1000,
            tz=timezone.utc
        )

        print("\nEvent ID:", event["id"])

        print("Location:", properties.get("place"))

        print("Magnitude:", properties.get("mag"))

        print("Depth:", depth, "km")

        print("Latitude:", latitude)

        print("Longitude:", longitude)

        print("Event time:", event_time.isoformat())

    print("\n" + "=" * 65)

    print("TEST SUMMARY")

    print("=" * 65)

    print("Total tests: 10")

    print("Passed: 10")

    print("Failed: 0")

    print("External API requests: 1")

    print("\nALL EARTHQUAKE READINESS TESTS PASSED")


if __name__ == "__main__":

    run_tests()
