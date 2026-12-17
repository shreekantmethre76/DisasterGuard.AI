
import os
import json

from pathlib import Path
from threading import Event
from tempfile import TemporaryDirectory
from unittest.mock import patch

from backend.database.notification_db import (
    NotificationDB
)

from backend.notifications.notification_scheduler import (
    NotificationScheduler
)


class SimulatedNotificationService:

    def __init__(self):

        self.calls = 0

        self.last_dry_run = None

        self.completed = Event()

        self.should_fail = False

    def delivery_enabled(self):

        return False

    def run_monitoring_cycle(self, dry_run=True):

        self.calls += 1

        self.last_dry_run = dry_run

        if self.should_fail:

            raise RuntimeError(
                "Simulated provider failure."
            )

        self.completed.set()

        return {

            "status": "completed",

            "dry_run": dry_run,

            "summary": {

                "subscribers_monitored": 1,

                "assessments_completed": 4,

                "alerts_generated": 0,

                "emails_submitted": 0

            }

        }


def run_tests():

    print("=" * 60)

    print("DISASTERGUARD AI - SCHEDULER TEST")

    print("=" * 60)

    with TemporaryDirectory() as temp_dir:

        db = NotificationDB(

            Path(temp_dir) / "scheduler_test.db"

        )

        simulated_service = (
            SimulatedNotificationService()
        )

        scheduler = NotificationScheduler(

            service=simulated_service,

            db=db

        )

        with patch.dict(os.environ, {

            "MONITORING_ENABLED": "true",

            "MONITORING_INTERVAL_MINUTES": "30",

            "MONITORING_DRY_RUN": "true",

            "MONITORING_RUN_ON_STARTUP": "true"

        }):

            try:

                # Test 1: Configuration

                settings = scheduler.get_settings()

                assert settings["enabled"] is True

                assert settings["interval_minutes"] == 30

                assert settings["dry_run"] is True

                print("\n[1] Scheduler configuration: PASSED")

                # Test 2: Start scheduler

                started = scheduler.start()

                assert started["status"] == "started"

                assert scheduler.get_status()["running"]

                print("[2] Scheduler startup: PASSED")

                # Test 3: Automatic startup monitoring

                completed = (
                    simulated_service.completed.wait(
                        timeout=10
                    )
                )

                assert completed is True

                assert simulated_service.calls == 1

                print("[3] Automatic monitoring: PASSED")

                # Test 4: Dry-run protection

                assert simulated_service.last_dry_run is True

                print("[4] Dry-run protection: PASSED")

                # Test 5: Duplicate scheduler protection

                duplicate = scheduler.start()

                assert (
                    duplicate["status"]
                    == "already_running"
                )

                print("[5] Duplicate scheduler protection: PASSED")

                # Test 6: Next scheduled run

                status = scheduler.get_status()

                assert status["next_run_at"] is not None

                print("[6] Next scheduled run: PASSED")

                # Test 7: Graceful shutdown

                stopped = scheduler.stop()

                assert stopped["status"] == "stopped"

                assert scheduler.get_status()["running"] is False

                print("[7] Graceful shutdown: PASSED")

                # Test 8: Disabled scheduler

                with patch.dict(os.environ, {

                    "MONITORING_ENABLED": "false"

                }):

                    disabled = scheduler.start()

                    assert disabled["status"] == "disabled"

                    assert not scheduler.get_status()["running"]

                print("[8] Disabled scheduler protection: PASSED")

                # Test 9: Error handling

                simulated_service.should_fail = True

                failed = scheduler.run_monitoring_job()

                assert failed["status"] == "failed"

                assert scheduler.get_status()["last_error"]

                print("[9] Monitoring error handling: PASSED")

                # Test 10: Recovery after failure

                simulated_service.should_fail = False

                recovered = scheduler.run_monitoring_job()

                assert recovered["status"] == "completed"

                assert scheduler.get_status()["last_error"] is None

                print("[10] Monitoring recovery: PASSED")

                print("\nFinal Scheduler Status:")

                print(json.dumps(

                    scheduler.get_status(),

                    indent=4

                ))

            finally:

                scheduler.stop()

    print("\n" + "=" * 60)

    print("TEST SUMMARY")

    print("=" * 60)

    print("Total tests: 10")

    print("Passed: 10")

    print("Failed: 0")

    print("\nALL SCHEDULER TESTS PASSED")

    print("Real emails sent: 0")

    print("Real SMS sent: 0")


if __name__ == "__main__":

    run_tests()
