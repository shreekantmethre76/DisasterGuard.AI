
import os
import json

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from unittest.mock import Mock, patch

from backend.services.national.national_scheduler import (
    NationalScheduler
)


TEST_SETTINGS = {

    "NATIONAL_AUTO_REFRESH_ENABLED": "true",

    "NATIONAL_REFRESH_ON_STARTUP": "false",

    "NATIONAL_REFRESH_INTERVAL_MINUTES": "15",

    "NATIONAL_REFRESH_ALLOW_LIVE_FETCH": "true"

}


def create_refresh_result(status="success"):

    return {

        "status": status,

        "refresh_performed": True,

        "retrieval_status": "new_assessment",

        "snapshot": {

            "snapshot_status": "fresh",

            "is_stale": False,

            "assessment": {

                "status": status,

                "summary": {

                    "configured_districts": 786,

                    "districts_with_weather": 786,

                    "weather_coverage_percentage": 100,

                    "flood_associated_locations": 2,

                    "earthquakes_recorded": 5,

                    "current_regional_cyclones": 0,

                    "landslide_associated_locations": 1,

                    "strong_wind_candidates": 3

                }

            }

        }

    }


def create_service():

    refresh_service = Mock()

    refresh_service.refresh.return_value = (
        create_refresh_result()
    )

    fake_scheduler = Mock()

    fake_scheduler.running = False

    def start_scheduler():

        fake_scheduler.running = True

    def stop_scheduler(wait=True):

        fake_scheduler.running = False

    fake_scheduler.start.side_effect = (
        start_scheduler
    )

    fake_scheduler.shutdown.side_effect = (
        stop_scheduler
    )

    fake_job = Mock()

    fake_job.next_run_time = (

        datetime.now(
            ZoneInfo("Asia/Kolkata")
        )

        + timedelta(minutes=15)

    )

    fake_scheduler.get_job.return_value = (
        fake_job
    )

    factory = Mock(
        return_value=fake_scheduler
    )

    service = NationalScheduler(

        refresh_service=refresh_service,

        scheduler_factory=factory

    )

    return service, fake_scheduler, factory


def run_tests():

    print("=" * 65)

    print(
        "DISASTERGUARD AI - "
        "NATIONAL SCHEDULER TEST"
    )

    print("=" * 65)

    # Test 1: Scheduler settings.

    service, scheduler, factory = create_service()

    settings = service.get_settings()

    assert settings["enabled"] is True

    assert settings["interval_minutes"] == 15

    assert settings["allow_live_fetch"] is True

    print("\n[1] Scheduler configuration: PASSED")

    # Test 2: Disabled scheduler.

    with patch.dict(os.environ, {

        "NATIONAL_AUTO_REFRESH_ENABLED": "false"

    }):

        assert service.start() is False

        factory.assert_not_called()

    print("[2] Disabled scheduler protection: PASSED")

    # Test 3: Scheduler startup.

    service, scheduler, factory = create_service()

    assert service.start() is True

    scheduler.start.assert_called_once()

    assert scheduler.running is True

    print("[3] Scheduler startup: PASSED")

    # Test 4: Scheduled job configuration.

    scheduler.add_job.assert_called_once()

    options = scheduler.add_job.call_args.kwargs

    assert options["trigger"] == "interval"

    assert options["minutes"] == 15

    assert options["id"] == service.JOB_ID

    assert options["max_instances"] == 1

    assert options["coalesce"] is True

    assert options["misfire_grace_time"] == 300

    assert "next_run_time" not in options

    print("[4] Scheduled job configuration: PASSED")

    # Test 5: Duplicate startup protection.

    assert service.start() is True

    factory.assert_called_once()

    scheduler.start.assert_called_once()

    print("[5] Duplicate scheduler protection: PASSED")

    # Test 6: Scheduler status.

    status = service.get_status()

    assert status["running"] is True

    assert status["next_run_at"] is not None

    assert status["timezone"] == "Asia/Kolkata"

    print("[6] Scheduler status: PASSED")

    # Test 7: Successful refresh execution.

    result = service.run_refresh_job()

    assert result["status"] == "success"

    assert service.last_cycle_status == "success"

    assert service.last_completed_at is not None

    assert service.last_error is None

    service.refresh_service.refresh.assert_called_once_with(

        allow_live_fetch=True,

        force=True

    )

    print("[7] Automatic refresh execution: PASSED")

    # Test 8: Summary aggregation.

    summary = service.last_cycle_summary

    assert summary["configured_districts"] == 786

    assert summary["districts_with_weather"] == 786

    assert summary["earthquakes_recorded"] == 5

    assert summary["flood_associated_locations"] == 2

    print("[8] Refresh summary aggregation: PASSED")

    # Test 9: Cache-only scheduler mode.

    service, scheduler, factory = create_service()

    with patch.dict(os.environ, {

        "NATIONAL_REFRESH_ALLOW_LIVE_FETCH": "false"

    }):

        service.run_refresh_job()

    service.refresh_service.refresh.assert_called_once_with(

        allow_live_fetch=False,

        force=True

    )

    print("[9] Cache-only scheduler mode: PASSED")

    # Test 10: Partial assessment.

    service, scheduler, factory = create_service()

    service.refresh_service.refresh.return_value = (
        create_refresh_result("partial")
    )

    result = service.run_refresh_job()

    assert result["status"] == "partial"

    assert service.last_cycle_status == "partial"

    print("[10] Partial assessment handling: PASSED")

    # Test 11: Failed refresh.

    service, scheduler, factory = create_service()

    service.refresh_service.refresh.return_value = {

        "status": "failed",

        "error": "Simulated provider outage",

        "snapshot": {

            "snapshot_status": "stale",

            "is_stale": True,

            "assessment": None

        }

    }

    result = service.run_refresh_job()

    assert result["status"] == "failed"

    assert service.last_error == (
        "Simulated provider outage"
    )

    assert service.last_cycle_summary[
        "snapshot_is_stale"
    ] is True

    print("[11] Failed refresh handling: PASSED")

    # Test 12: Unexpected exception.

    service, scheduler, factory = create_service()

    service.refresh_service.refresh.side_effect = (

        RuntimeError(
            "Simulated unexpected failure"
        )

    )

    result = service.run_refresh_job()

    assert result["status"] == "failed"

    assert service.last_error is not None

    assert service.job_lock.locked() is False

    print("[12] Unexpected exception protection: PASSED")

    # Test 13: Concurrent job protection.

    service, scheduler, factory = create_service()

    service.job_lock.acquire()

    try:

        result = service.run_refresh_job()

        assert result["status"] == "busy"

        service.refresh_service.refresh.assert_not_called()

    finally:

        service.job_lock.release()

    print("[13] Concurrent job protection: PASSED")

    # Test 14: Immediate startup refresh.

    service, scheduler, factory = create_service()

    with patch.dict(os.environ, {

        "NATIONAL_REFRESH_ON_STARTUP": "true"

    }):

        service.start()

        options = scheduler.add_job.call_args.kwargs

        assert "next_run_time" in options

        assert options["next_run_time"] is not None

    print("[14] Immediate startup configuration: PASSED")

    # Test 15: Invalid refresh interval.

    with patch.dict(os.environ, {

        "NATIONAL_REFRESH_INTERVAL_MINUTES": "0"

    }):

        try:

            service.get_settings()

            raise AssertionError(
                "Invalid interval accepted."
            )

        except ValueError:

            pass

    print("[15] Refresh interval validation: PASSED")

    # Test 16: Scheduler shutdown.

    assert service.stop() is True

    scheduler.shutdown.assert_called_once_with(
        wait=True
    )

    assert service.scheduler is None

    assert service.get_status()["running"] is False

    print("[16] Graceful scheduler shutdown: PASSED")

    # Test 17: Disabled job execution.

    service, scheduler, factory = create_service()

    with patch.dict(os.environ, {

        "NATIONAL_AUTO_REFRESH_ENABLED": "false"

    }):

        result = service.run_refresh_job()

        assert result["status"] == "disabled"

        service.refresh_service.refresh.assert_not_called()

    print("[17] Disabled job execution: PASSED")

    # Test 18: JSON compatibility.

    service, scheduler, factory = create_service()

    service.start()

    service.run_refresh_job()

    status = service.get_status()

    json.dumps(
        status,
        allow_nan=False
    )

    service.stop()

    print("[18] JSON compatibility: PASSED")

    print("\n" + "=" * 65)

    print("FINAL TEST SUMMARY")

    print("=" * 65)

    print("Total tests: 18")

    print("Passed: 18")

    print("Failed: 0")

    print("External API requests: 0")

    print("Real background jobs started: 0")

    print(
        "\nALL NATIONAL SCHEDULER TESTS PASSED"
    )


if __name__ == "__main__":

    with patch.dict(
        os.environ,
        TEST_SETTINGS
    ):

        with patch(

            "requests.sessions.Session.request",

            side_effect=AssertionError(
                "Unexpected external API request."
            )

        ):

            run_tests()
