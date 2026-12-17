
# DisasterGuard AI - Live Notification Integration Test

import backend.rag

import os
import json
import argparse

from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime, timezone
from unittest.mock import patch
from uuid import uuid4

from dotenv import load_dotenv

from backend.database.notification_db import (
    NotificationDB
)

from backend.services.model_loader import (
    model_loader
)

from backend.notifications.notification_service import (
    NotificationService
)


BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")


def print_heading(title):

    print("\n" + "=" * 65)

    print(title)

    print("=" * 65)


def run_test(send_email=False):

    print_heading(
        "DISASTERGUARD AI - LIVE NOTIFICATION TEST"
    )

    print(
        "Mode:",
        "LIVE EMAIL TEST" if send_email else "DRY RUN"
    )

    passed = 0

    total = 8 if send_email else 5

    # ==========================================
    # APPROVED RECIPIENT
    # ==========================================

    approved_emails = [

        email.strip().lower()

        for email in os.getenv(
            "APPROVED_NOTIFICATION_EMAILS",
            ""
        ).split(",")

        if email.strip()

    ]

    if not approved_emails:

        raise RuntimeError(
            "Configure APPROVED_NOTIFICATION_EMAILS in .env."
        )

    recipient = approved_emails[0]

    if not NotificationService.recipient_allowed(
        recipient
    ):

        raise RuntimeError(
            "Recipient is not approved."
        )

    if NotificationService.delivery_enabled():

        raise RuntimeError(
            "Set AUTO_NOTIFICATION_ENABLED=false "
            "before running this test."
        )

    if send_email:

        if os.getenv(
            "EMAIL_ENABLED",
            "false"
        ).lower() != "true":

            raise RuntimeError(
                "Set EMAIL_ENABLED=true in .env."
            )

        confirmation = input(
            "\nSend one test email to your approved "
            "recipient? Type YES: "
        )

        if confirmation.strip() != "YES":

            print("Email test cancelled.")

            return

    # ==========================================
    # LOAD MODELS
    # ==========================================

    print_heading("LOADING ML MODELS")

    model_loader.load_all_models()

    with TemporaryDirectory() as directory:

        database = NotificationDB(

            Path(directory)
            / "live_notification_test.db"

        )

        database.initialize_database()

        service = NotificationService(
            db=database
        )

        # ==========================================
        # TEST 1 - SUBSCRIBER CREATION
        # ==========================================

        print_heading(
            "TEST 1 - SUBSCRIBER CREATION"
        )

        subscriber = database.add_subscriber(

            name="DisasterGuard AI Test User",

            email=recipient,

            phone=None,

            location_name="Bengaluru, Karnataka",

            latitude=12.9716,

            longitude=77.5946,

            disaster_types=[
                "flood",
                "earthquake",
                "cyclone",
                "landslide"
            ],

            forecast_days=7,

            email_enabled=True,

            sms_enabled=False,

            consent=True

        )

        assert subscriber["active"]

        assert subscriber["email_enabled"]

        assert len(
            subscriber["disaster_types"]
        ) == 4

        print("Subscription created successfully.")

        print("Subscriber ID:", subscriber["id"])

        print(
            "Location:",
            subscriber["location_name"]
        )

        print(
            "Disasters:",
            subscriber["disaster_types"]
        )

        print("PASSED")

        passed += 1

        # ==========================================
        # TEST 2 - REAL DISASTER MONITORING
        # ==========================================

        print_heading(
            "TEST 2 - LIVE DISASTER MONITORING"
        )

        print(
            "Retrieving actual disaster and weather data..."
        )

        print(
            "This may take some time."
        )

        result = service.run_monitoring_cycle(
            dry_run=True
        )

        print(
            json.dumps(
                result.get("summary", {}),
                indent=4
            )
        )

        assert result["dry_run"] is True

        assert result["summary"][
            "subscribers_monitored"
        ] == 1

        assert result["summary"][
            "emails_submitted"
        ] == 0

        assert (
            result["summary"]["assessments_completed"]
            + result["summary"]["assessment_errors"]
        ) == 4

        for item in result["results"]:

            print("\nAssessment status:")

            for assessment in item["assessments"]:

                print(

                    assessment["disaster_type"].upper(),

                    ":",

                    assessment["status"],

                    "| Alerts:",

                    assessment["alerts_generated"]

                )

                for warning in assessment.get(
                    "coverage_warnings", []
                ):

                    print("Coverage warning:", warning)

            for error in item["errors"]:

                print(
                    "Provider or assessment error:",
                    error["disaster_type"]
                )

        print("\nMonitoring status:", result["status"])

        if result["summary"]["assessment_errors"]:

            print(
                "PARTIAL: Some live assessments failed."
            )

        elif result["status"] == "partial":

            print(
                "PARTIAL: Assessment coverage incomplete."
            )

        else:

            print("Live monitoring completed.")

        print("Monitoring workflow: PASSED")

        passed += 1

        # ==========================================
        # TEST 3 - DRY-RUN DATABASE PROTECTION
        # ==========================================

        print_heading(
            "TEST 3 - DRY-RUN PROTECTION"
        )

        history = database.get_notification_history(

            subscriber_id=subscriber["id"],

            limit=50

        )

        assert len(history) == 0

        print("Emails submitted: 0")

        print("Notification history records: 0")

        print("PASSED")

        passed += 1

        # ==========================================
        # TEST MESSAGE
        # ==========================================

        test_alert = {

            "disaster_type": "flood",

            "alert_key": (
                "integration_test:"
                + uuid4().hex
            ),

            "subject": (
                "[TEST ONLY] DisasterGuard AI "
                "Notification Verification"
            ),

            "message": (

                "DisasterGuard AI - Notification Test\n\n"

                "This is a technical integration test.\n"

                "This is NOT a disaster warning.\n"

                "No flood or other disaster is being "
                "reported by this message.\n\n"

                "Purpose: Verify email delivery, "
                "notification history and duplicate "
                "prevention.\n\n"

                "Project: DisasterGuard AI\n"

                "Generated at: "

                + datetime.now(
                    timezone.utc
                ).isoformat()

                + "\n\nNo emergency action is required."

            )

        }

        # ==========================================
        # TEST 4 - NOTIFICATION PREVIEW
        # ==========================================

        print_heading(
            "TEST 4 - NOTIFICATION PREVIEW"
        )

        preview = service.deliver_alert(

            subscriber=subscriber,

            alert=test_alert,

            dry_run=True

        )

        assert preview["status"] == "preview"

        print("Subject:", preview["subject"])

        print("Delivery status:", preview["status"])

        print("PASSED")

        passed += 1

        # ==========================================
        # OPTIONAL REAL EMAIL TESTS
        # ==========================================

        if send_email:

            print_heading(
                "TEST 5 - REAL EMAIL SUBMISSION"
            )

            # Enable delivery only inside this test
            # process, for the explicitly labelled email.

            with patch.dict(

                os.environ,

                {
                    "AUTO_NOTIFICATION_ENABLED": "true"
                }

            ):

                delivery = service.deliver_alert(

                    subscriber=subscriber,

                    alert=test_alert,

                    dry_run=False

                )

            print(
                "Delivery status:",
                delivery["status"]
            )

            assert delivery["status"] == "submitted", (
                "Email submission failed. "
                "Check Gmail SMTP configuration."
            )

            assert not service.delivery_enabled()

            print("Email accepted by SMTP provider.")

            print("Notification ID:",
                  delivery["notification_id"])

            print("PASSED")

            passed += 1

            # ======================================
            # TEST 6 - NOTIFICATION HISTORY
            # ======================================

            print_heading(
                "TEST 6 - NOTIFICATION HISTORY"
            )

            history = database.get_notification_history(

                subscriber_id=subscriber["id"],

                limit=50

            )

            assert len(history) == 1

            record = history[0]

            assert record["status"] == "submitted"

            assert record["channel"] == "email"

            assert record["alert_key"] == (
                test_alert["alert_key"]
            )

            print("History records:", len(history))

            print("Channel:", record["channel"])

            print("Status:", record["status"])

            print("Subject:", record["subject"])

            print("PASSED")

            passed += 1

            # ======================================
            # TEST 7 - DUPLICATE PREVENTION
            # ======================================

            print_heading(
                "TEST 7 - DUPLICATE PREVENTION"
            )

            # Mock SMTP to guarantee that a second
            # email cannot be sent during this test.

            with patch.object(

                service.email_sender,

                "send_email",

                side_effect=AssertionError(
                    "Duplicate email attempted."
                )

            ) as sender:

                with patch.dict(

                    os.environ,

                    {
                        "AUTO_NOTIFICATION_ENABLED":
                            "true"
                    }

                ):

                    duplicate = service.deliver_alert(

                        subscriber=subscriber,

                        alert=test_alert,

                        dry_run=False

                    )

                sender.assert_not_called()

            assert duplicate["status"] == "duplicate"

            print(
                "Second delivery:",
                duplicate["status"]
            )

            print("Additional emails sent: 0")

            print("PASSED")

            passed += 1

        # ==========================================
        # FINAL TEST - UNSUBSCRIBE
        # ==========================================

        print_heading(
            "FINAL TEST - UNSUBSCRIBE PROTECTION"
        )

        database.deactivate_subscriber(
            subscriber["id"]
        )

        inactive = database.get_subscriber(
            subscriber["id"]
        )

        assert not inactive["active"]

        blocked = service.deliver_alert(

            subscriber=subscriber,

            alert=test_alert,

            dry_run=True

        )

        assert blocked["status"] == "skipped"

        assert len(
            database.get_active_subscribers()
        ) == 0

        print("Subscription deactivated.")

        print("Further notifications blocked.")

        print("PASSED")

        passed += 1

    # ==========================================
    # FINAL SUMMARY
    # ==========================================

    print_heading("FINAL TEST SUMMARY")

    print(f"Tests passed: {passed}/{total}")

    print("Real email requested:", send_email)

    print("Temporary database cleaned up: True")

    print("Production database modified: False")

    print(
        "Automatic email delivery enabled:",
        service.delivery_enabled()
    )

    if send_email:

        print(
            "\nCheck your email inbox and spam folder "
            "for the TEST ONLY message."
        )

    print(
        "\nNOTIFICATION INTEGRATION TEST COMPLETED"
    )


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(

        "--send-email",

        action="store_true",

        help="Send one explicitly labelled test email."

    )

    args = parser.parse_args()

    run_test(
        send_email=args.send_email
    )
