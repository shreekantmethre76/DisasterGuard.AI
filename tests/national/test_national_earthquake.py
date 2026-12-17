
import json

from datetime import datetime, timezone, timedelta

from unittest.mock import Mock, patch

from backend.services.national.national_earthquake_service import (
    NationalEarthquakeService
)


def create_event(event_id, magnitude, hours_ago):

    event_time = (

        datetime.now(timezone.utc)

        - timedelta(hours=hours_ago)

    )

    return {

        "type": "Feature",

        "id": event_id,

        "properties": {

            "mag": magnitude,

            "place": "Simulated earthquake location",

            "time": int(
                event_time.timestamp() * 1000
            ),

            "status": "reviewed",

            "url": None

        },

        "geometry": {

            "type": "Point",

            "coordinates": [
                85.0,
                27.0,
                15.0
            ]

        }

    }


def run_tests():

    print("=" * 65)

    print("DISASTERGUARD AI - NATIONAL EARTHQUAKE TEST")

    print("=" * 65)

    cache = Mock()

    model = Mock()

    model.predict_earthquake.return_value = {

        "predicted_class": 1,

        "model_score": 0.80

    }

    service = NationalEarthquakeService(

        cache=cache,

        model_service=model

    )

    events = [

        create_event("TEST001", 3.5, 2),

        create_event("TEST002", 4.5, 5),

        create_event("TEST003", 5.5, 48),

        create_event("TEST004", 6.2, 240)

    ]

    now = datetime.now(timezone.utc)

    raw_data = {

        "fetched_at": now.isoformat(),

        "start_time": (

            now - timedelta(days=30)

        ).isoformat(),

        "features": events

    }

    # Test 1: Event processing

    event = service.process_event(events[0])

    assert event["event_id"] == "TEST001"

    assert event["magnitude"] == 3.5

    assert event["depth_km"] == 15.0

    print("\n[1] Event processing: PASSED")

    # Test 2: Magnitude classification

    assert service.get_magnitude_class(3.5) == 0

    assert service.get_magnitude_class(4.5) == 1

    assert service.get_magnitude_class(5.5) == 2

    assert service.get_magnitude_class(6.2) == 3

    print("[2] Magnitude classification: PASSED")

    # Test 3: Feature compatibility

    required_features = [

        "latitude",

        "longitude",

        "depth_km",

        "year",

        "month",

        "hour"

    ]

    assert all(

        feature in event

        for feature in required_features

    )

    print("[3] Model feature compatibility: PASSED")

    # Test 4: Event summary

    processed = [

        service.process_event(item)

        for item in events

    ]

    summary = service.create_summary(

        processed,

        now

    )

    assert summary["events_analyzed"] == 4

    print("[4] Earthquake summary: PASSED")

    # Test 5: Recent activity

    assert summary["events_last_24_hours"] == 2

    assert summary["events_last_7_days"] == 3

    print("[5] Recent activity analysis: PASSED")

    # Test 6: Strongest earthquake

    assert summary["maximum_magnitude"] == 6.2

    assert (

        summary["strongest_earthquake"]["event_id"]

        == "TEST004"

    )

    print("[6] Strongest earthquake: PASSED")

    # Test 7: Magnitude distribution

    distribution = summary["magnitude_distribution"]

    assert distribution["below_4"] == 1

    assert distribution["4_to_below_5"] == 1

    assert distribution["5_to_below_6"] == 1

    assert distribution["6_and_above"] == 1

    print("[7] Magnitude distribution: PASSED")

    # Test 8: ML integration

    analysis = service.analyze_with_model(processed)

    assert analysis["predictions_generated"] == 4

    assert analysis["future_prediction_available"] is False

    print("[8] ML integration: PASSED")

    # Test 9: Cached national assessment

    cache.get.return_value = {

        "data": raw_data

    }

    with patch.object(

        service,

        "fetch_earthquakes"

    ) as fetch:

        result = service.assess_national_earthquakes(

            allow_live_fetch=False

        )

        fetch.assert_not_called()

    assert result["status"] == "success"

    assert result["retrieval_status"] == "cached"

    assert result["summary"]["events_analyzed"] == 4

    print("[9] Cached national assessment: PASSED")

    # Test 10: JSON compatibility

    json.dumps(result, allow_nan=False)

    print("[10] JSON compatibility: PASSED")

    # Test 11: Duplicate event protection

    duplicate_data = dict(raw_data)

    duplicate_data["features"] = events + [events[0]]

    cache.get.return_value = {

        "data": duplicate_data

    }

    result = service.assess_national_earthquakes()

    assert result["status"] == "partial"

    assert result["summary"]["events_analyzed"] == 4

    assert result["summary"]["events_skipped"] == 1

    print("[11] Duplicate event protection: PASSED")

    # Test 12: Empty event response

    empty_data = dict(raw_data)

    empty_data["features"] = []

    cache.get.return_value = {

        "data": empty_data

    }

    result = service.assess_national_earthquakes()

    assert result["status"] == "success"

    assert result["summary"]["events_analyzed"] == 0

    assert result["summary"]["maximum_magnitude"] is None

    print("[12] Empty event handling: PASSED")

    # Test 13: Cache-only protection

    cache.get.return_value = None

    with patch.object(

        service,

        "fetch_earthquakes"

    ) as fetch:

        result = service.assess_national_earthquakes(

            allow_live_fetch=False

        )

        fetch.assert_not_called()

    assert result["status"] == "unavailable"

    assert result["summary"] is None

    print("[13] Cache-only protection: PASSED")

    # Test 14: Provider failure

    with patch.object(

        service,

        "fetch_earthquakes",

        side_effect=RuntimeError(
            "Simulated provider failure"
        )

    ):

        result = service.assess_national_earthquakes(

            allow_live_fetch=True

        )

    assert result["status"] == "unavailable"

    assert result["provider_error"] is not None

    print("[14] Provider failure handling: PASSED")

    # Test 15: Successful retrieval and caching

    with patch.object(

        service,

        "fetch_earthquakes",

        return_value=raw_data

    ):

        result = service.assess_national_earthquakes(

            allow_live_fetch=True

        )

    assert result["status"] == "success"

    assert result["retrieval_status"] == "live"

    cache.set.assert_called()

    print("[15] Successful retrieval and caching: PASSED")

    # Test 16: Future prediction protection

    assert result["future_prediction_available"] is False

    print("[16] Future prediction protection: PASSED")

    print("\n" + "=" * 65)

    print("TEST SUMMARY")

    print("=" * 65)

    print("Total tests: 16")

    print("Passed: 16")

    print("Failed: 0")

    print("External API requests: 0")

    print("\nALL NATIONAL EARTHQUAKE TESTS PASSED")


if __name__ == "__main__":

    run_tests()
