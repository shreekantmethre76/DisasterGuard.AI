
import os
import json

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from backend.database.notification_db import NotificationDB

from backend.notifications.notification_service import (
    NotificationService
)


class SimulatedAssessmentService:

    def assess_disaster(
        self,
        disaster_type,
        latitude,
        longitude,
        location_name,
        forecast_days
    ):

        return {

            "status": "success",

            "disaster_type": disaster_type,

            "location": {

                "name": location_name,

                "latitude": latitude,

                "longitude": longitude

            },

            "assessment": {

                "daily_predictions": [

                    {

                        "date": "2026-12-15",

                        "predicted_class": 1,

                        "rainfall_mm": 150.0,

                        "river_discharge_m3s": 800.0

                    }

                ]

            }

        }


class SimulatedEmailService:

    def __init__(self):

        self.sent_messages = []

    def send_email(
        self,
        recipient,
        subject,
        message
    ):

        self.sent_messages.append({

            "recipient": recipient,

            "subject": subject,

            "message": message

        })

        return {

            "success": True,

            "message": "Simulated SMTP acceptance."

        }


def run_tests():

    print("=" * 60)

    print("DISASTERGUARD AI - NOTIFICATION ENGINE TEST")

    print("=" * 60)

    with TemporaryDirectory() as temp_dir:

        db = NotificationDB(

            Path(temp_dir) / "monitoring_test.db"

        )

        db.initialize_database()

        simulated_email = SimulatedEmailService()

        service = NotificationService(

            db=db,

            assessment_service=SimulatedAssessmentService(),

            email_sender=simulated_email

        )

        subscriber = db.add_subscriber(

            name="Test User",

            email="test@example.com",

            location_name="Test Location",

            latitude=12.9716,

            longitude=77.5946,

            disaster_types=["flood"],

            email_enabled=True,

            sms_enabled=False,

            forecast_days=1,

            consent=True

        )

        subscriber_id = subscriber["id"]

        print("\n[1] Test subscriber created: PASSED")

        # Test dry-run mode

        preview = service.run_monitoring_cycle(

            dry_run=True

        )

        assert preview["summary"]["alerts_generated"] == 1

        assert preview["summary"]["notifications_previewed"] == 1

        assert len(simulated_email.sent_messages) == 0

        assert len(db.get_notification_history(
            subscriber_id
        )) == 0

        print("[2] Dry-run protection: PASSED")

        # Test automatic delivery disabled

        with patch.dict(os.environ, {

            "AUTO_NOTIFICATION_ENABLED": "false",

            "APPROVED_NOTIFICATION_EMAILS": "test@example.com"

        }):

            blocked = service.run_monitoring_cycle(

                dry_run=False

            )

            assert blocked["summary"]["emails_submitted"] == 0

            assert len(simulated_email.sent_messages) == 0

        print("[3] Disabled delivery protection: PASSED")

        # Test unapproved recipient protection

        with patch.dict(os.environ, {

            "AUTO_NOTIFICATION_ENABLED": "true",

            "APPROVED_NOTIFICATION_EMAILS": ""

        }):

            blocked = service.run_monitoring_cycle(

                dry_run=False

            )

            assert blocked["summary"]["emails_submitted"] == 0

            assert len(simulated_email.sent_messages) == 0

        print("[4] Recipient protection: PASSED")

        # Test simulated automatic email delivery

        with patch.dict(os.environ, {

            "AUTO_NOTIFICATION_ENABLED": "true",

            "APPROVED_NOTIFICATION_EMAILS": "test@example.com"

        }):

            first = service.run_monitoring_cycle(

                dry_run=False

            )

            assert first["summary"]["emails_submitted"] == 1

            assert len(simulated_email.sent_messages) == 1

            print("[5] Automatic email submission: PASSED")

            # Test duplicate prevention

            second = service.run_monitoring_cycle(

                dry_run=False

            )

            assert second["summary"]["duplicates_prevented"] == 1

            assert second["summary"]["emails_submitted"] == 0

            assert len(simulated_email.sent_messages) == 1

            print("[6] Duplicate prevention: PASSED")

            # Test notification history

            history = db.get_notification_history(

                subscriber_id

            )

            assert len(history) == 1

            assert history[0]["status"] == "submitted"

            print("[7] Notification history: PASSED")

            # Test unsubscribe protection

            db.deactivate_subscriber(subscriber_id)

            third = service.run_monitoring_cycle(

                dry_run=False

            )

            assert third["summary"]["subscribers_monitored"] == 0

            assert len(simulated_email.sent_messages) == 1

            print("[8] Unsubscribe protection: PASSED")

        print("\nFirst Monitoring Cycle Summary:")

        print(json.dumps(

            first["summary"],

            indent=4

        ))

        print("\n" + "=" * 60)

        print("TEST SUMMARY")

        print("=" * 60)

        print("Total tests: 8")

        print("Passed: 8")

        print("Failed: 0")

        print("\nALL NOTIFICATION ENGINE TESTS PASSED")

        print("Real emails sent: 0")

        print("Real SMS sent: 0")


if __name__ == "__main__":

    run_tests()
