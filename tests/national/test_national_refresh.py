
import json
import tempfile

from pathlib import Path

from unittest.mock import Mock, patch

from backend.services.national.national_cache import (
    NationalCache
)

from backend.services.national.national_refresh_service import (
    NationalRefreshService
)


def create_assessment(status="success"):

    return {

        "status": status,

        "country": "India",

        "forecast_days": 7,

        "summary": {

            "configured_districts": 786,

            "districts_with_weather": 786,

            "districts_screened": 786,

            "weather_coverage_percentage": 100

        },

        "services": {},

        "map_points": [],

        "experimental": True,

        "forecast_accuracy_validated": False,

        "nationwide_complete_coverage": False

    }


def create_service():

    assessment_service = Mock()

    cache = Mock()

    cache.get.return_value = None

    cache.get_status.return_value = {

        "persistent_storage": True

    }

    assessment_service.assess_india.return_value = (
        create_assessment()
    )

    service = NationalRefreshService(

        assessment_service=assessment_service,

        cache=cache

    )

    return service


def create_cached_snapshot(
    expired=False
):

    return {

        "data": create_assessment(),

        "cached_at":
            "2026-12-17T00:00:00+00:00",

        "expires_at":
            "2026-12-17T00:15:00+00:00",

        "age_hours":
            1.0 if expired else 0.1,

        "is_expired":
            expired

    }


def run_tests():

    print("=" * 65)

    print(
        "DISASTERGUARD AI - NATIONAL REFRESH TEST"
    )

    print("=" * 65)

    # Test 1: Monitoring points.

    service = create_service()

    points = service.get_monitoring_points()

    assert points[
        "configured_monitoring_points"
    ] == 786

    assert points[
        "configured_states_and_territories"
    ] == 36

    assert len(
        points["monitoring_points"]
    ) == 786

    print("\n[1] Configured monitoring points: PASSED")

    # Test 2: Missing snapshot.

    snapshot = service.get_snapshot()

    assert snapshot["snapshot_available"] is False

    assert snapshot["snapshot_status"] == "missing"

    print("[2] Missing snapshot handling: PASSED")

    # Test 3: Fresh snapshot.

    service.cache.get.return_value = (
        create_cached_snapshot()
    )

    snapshot = service.get_snapshot()

    assert snapshot["snapshot_available"] is True

    assert snapshot["snapshot_status"] == "fresh"

    assert snapshot["is_stale"] is False

    print("[3] Fresh snapshot retrieval: PASSED")

    # Test 4: Stale snapshot.

    service.cache.get.return_value = (
        create_cached_snapshot(expired=True)
    )

    snapshot = service.get_snapshot()

    assert snapshot["snapshot_status"] == "stale"

    assert snapshot["is_stale"] is True

    print("[4] Stale snapshot identification: PASSED")

    # Test 5: Reuse fresh snapshot.

    service = create_service()

    service.cache.get.return_value = (
        create_cached_snapshot()
    )

    result = service.refresh()

    assert result["refresh_performed"] is False

    assert result["retrieval_status"] == "cached"

    service.assessment_service\
        .assess_india\
        .assert_not_called()

    print("[5] Fresh snapshot reuse: PASSED")

    # Test 6: New assessment.

    service = create_service()

    service.cache.get.side_effect = [

        None,

        create_cached_snapshot()

    ]

    result = service.refresh()

    assert result["status"] == "success"

    assert result["refresh_performed"] is True

    service.cache.set.assert_called_once()

    print("[6] New assessment persistence: PASSED")

    # Test 7: Cache-only mode.

    service.assessment_service\
        .assess_india\
        .assert_called_once_with(

            forecast_days=7,

            allow_live_fetch=False

        )

    print("[7] Cache-only protection: PASSED")

    # Test 8: Explicit live refresh.

    service = create_service()

    service.cache.get.side_effect = [

        None,

        create_cached_snapshot()

    ]

    result = service.refresh(
        allow_live_fetch=True
    )

    service.assessment_service\
        .assess_india\
        .assert_called_once_with(

            forecast_days=7,

            allow_live_fetch=True

        )

    print("[8] Explicit live refresh: PASSED")

    # Test 9: Forced refresh.

    service = create_service()

    service.cache.get.return_value = (
        create_cached_snapshot()
    )

    result = service.refresh(
        force=True
    )

    assert result["refresh_performed"] is True

    service.assessment_service\
        .assess_india\
        .assert_called_once()

    print("[9] Forced refresh: PASSED")

    # Test 10: Partial assessment.

    service = create_service()

    service.assessment_service\
        .assess_india.return_value = (

            create_assessment("partial")

        )

    service.cache.get.side_effect = [

        None,

        create_cached_snapshot()

    ]

    result = service.refresh()

    assert result["status"] == "partial"

    service.cache.set.assert_called_once()

    print("[10] Partial assessment persistence: PASSED")

    # Test 11: Unavailable assessment.

    service = create_service()

    service.assessment_service\
        .assess_india.return_value = {

            "status": "unavailable"

        }

    result = service.refresh()

    assert result["status"] == "failed"

    service.cache.set.assert_not_called()

    print("[11] Unavailable assessment protection: PASSED")

    # Test 12: Preserve previous snapshot.

    service = create_service()

    service.cache.get.side_effect = [

        None,

        create_cached_snapshot(expired=True)

    ]

    service.assessment_service\
        .assess_india.side_effect = (

            RuntimeError(
                "Simulated provider failure"
            )

        )

    result = service.refresh()

    assert result["status"] == "failed"

    assert result["retrieval_status"] == (
        "previous_snapshot"
    )

    assert result["snapshot"]["is_stale"] is True

    service.cache.set.assert_not_called()

    print("[12] Previous snapshot preservation: PASSED")

    # Test 13: Concurrent refresh protection.

    service = create_service()

    service.lock.acquire()

    try:

        result = service.refresh()

        assert result["status"] == "busy"

        service.assessment_service\
            .assess_india\
            .assert_not_called()

    finally:

        service.lock.release()

    print("[13] Concurrent refresh protection: PASSED")

    # Test 14: Invalid refresh parameters.

    try:

        service.refresh(
            allow_live_fetch="true"
        )

        raise AssertionError(
            "Invalid live fetch parameter accepted."
        )

    except ValueError:

        pass

    print("[14] Parameter validation: PASSED")

    # Test 15: Refresh status.

    service = create_service()

    status = service.get_status()

    assert status["forecast_days"] == 7

    assert status["persistent_storage"] is True

    assert status["refresh_in_progress"] is False

    print("[15] Refresh status: PASSED")

    # Test 16: JSON compatibility.

    json.dumps(
        status,
        allow_nan=False
    )

    json.dumps(
        points,
        allow_nan=False
    )

    print("[16] JSON compatibility: PASSED")

    # Test 17: Invalid numerical data protection.

    service = create_service()

    invalid = create_assessment()

    invalid["summary"][
        "weather_coverage_percentage"
    ] = float("nan")

    service.assessment_service\
        .assess_india.return_value = invalid

    result = service.refresh()

    assert result["status"] == "failed"

    service.cache.set.assert_not_called()

    print("[17] Invalid numerical data protection: PASSED")

    # Test 18: Persistent SQLite snapshot.

    with tempfile.TemporaryDirectory() as folder:

        database_path = (
            Path(folder) / "test_national_cache.db"
        )

        cache = NationalCache(
            db_path=database_path
        )

        service = create_service()

        service.cache = cache

        result = service.refresh()

        assert result["status"] == "success"

        restarted_cache = NationalCache(
            db_path=database_path
        )

        restarted_service = create_service()

        restarted_service.cache = restarted_cache

        snapshot = restarted_service.get_snapshot()

        assert snapshot[
            "snapshot_available"
        ] is True

        assert snapshot["assessment"][
            "country"
        ] == "India"

        restarted_service.assessment_service\
            .assess_india\
            .assert_not_called()

    print("[18] Persistent SQLite snapshot: PASSED")

    print("\n" + "=" * 65)

    print("FINAL TEST SUMMARY")

    print("=" * 65)

    print("Total tests: 18")

    print("Passed: 18")

    print("Failed: 0")

    print("Configured monitoring points: 786")

    print("External API requests: 0")

    print(
        "\nALL NATIONAL REFRESH TESTS PASSED"
    )


if __name__ == "__main__":

    with patch(

        "requests.sessions.Session.request",

        side_effect=AssertionError(
            "Unexpected external API request."
        )

    ):

        run_tests()
