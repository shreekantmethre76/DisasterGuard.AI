
from pathlib import Path
from tempfile import TemporaryDirectory

from backend.database.notification_db import NotificationDB


def run_tests():

    print("=" * 55)
    print("DISASTERGUARD AI - DATABASE TEST")
    print("=" * 55)

    with TemporaryDirectory() as temp_dir:

        db = NotificationDB(
            Path(temp_dir) / "test_notifications.db"
        )

        db.initialize_database()

        print("\n[1] Database initialization: PASSED")

        # Test subscriber registration

        subscriber = db.add_subscriber(

            name="Test User",

            email="test@example.com",

            location_name="Bengaluru",

            latitude=12.9716,

            longitude=77.5946,

            disaster_types=[
                "flood",
                "earthquake",
                "cyclone",
                "landslide"
            ],

            email_enabled=True,

            sms_enabled=False,

            forecast_days=7,

            consent=True

        )

        subscriber_id = subscriber["id"]

        assert subscriber["active"] is True

        assert len(subscriber["disaster_types"]) == 4

        print("[2] Subscriber registration: PASSED")

        # Test subscriber retrieval

        active_subscribers = db.get_active_subscribers()

        assert len(active_subscribers) == 1

        print("[3] Active subscriber retrieval: PASSED")

        # Test notification creation

        alert_key = "flood:bengaluru:test-date"

        notification_id = db.create_notification(

            subscriber_id=subscriber_id,

            disaster_type="flood",

            alert_key=alert_key,

            channel="email",

            subject="Database Test",

            message="Test record only. No real disaster alert."

        )

        assert notification_id is not None

        print("[4] Notification creation: PASSED")

        # Test duplicate prevention

        duplicate = db.create_notification(

            subscriber_id=subscriber_id,

            disaster_type="flood",

            alert_key=alert_key,

            channel="email",

            subject="Duplicate Test",

            message="This record should not be inserted."

        )

        assert duplicate is None

        assert db.notification_exists(
            subscriber_id,
            alert_key,
            "email"
        )

        print("[5] Duplicate prevention: PASSED")

        # Test status update (simulated delivery)

        updated = db.update_notification_status(

            notification_id=notification_id,

            status="delivered",

            provider_id="simulated-test-delivery"

        )

        assert updated is True

        print("[6] Notification status update: PASSED")

        # Test history

        history = db.get_notification_history(
            subscriber_id
        )

        assert len(history) == 1

        assert history[0]["status"] == "delivered"

        print("[7] Notification history: PASSED")

        # Test consent validation

        try:

            db.add_subscriber(

                name="No Consent User",

                email="test@example.com",

                location_name="Bengaluru",

                latitude=12.9716,

                longitude=77.5946,

                disaster_types=["flood"],

                email_enabled=True,

                consent=False

            )

        except ValueError:

            print("[8] Consent validation: PASSED")

        else:

            raise AssertionError(
                "Subscriber without consent was accepted."
            )

        # Test disabled SMS channel

        sms_notification = db.create_notification(

            subscriber_id=subscriber_id,

            disaster_type="flood",

            alert_key="sms-test",

            channel="sms",

            message="SMS channel test."

        )

        assert sms_notification is None

        print("[9] Disabled channel protection: PASSED")

        # Test unsubscribe

        deactivated = db.deactivate_subscriber(
            subscriber_id
        )

        assert deactivated is True

        assert len(db.get_active_subscribers()) == 0

        blocked = db.create_notification(

            subscriber_id=subscriber_id,

            disaster_type="flood",

            alert_key="after-unsubscribe",

            channel="email",

            message="This notification must be blocked."

        )

        assert blocked is None

        print("[10] Unsubscribe protection: PASSED")

        # Final status

        print("\nDatabase Status:")

        for key, value in db.get_database_status().items():

            print(f"{key}: {value}")

        print("\n" + "=" * 55)
        print("TEST SUMMARY")
        print("=" * 55)

        print("Total tests: 10")
        print("Passed: 10")
        print("Failed: 0")

        print("\nALL DATABASE TESTS PASSED")


if __name__ == "__main__":

    run_tests()
