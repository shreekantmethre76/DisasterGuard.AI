
# DisasterGuard AI - Live OTP Integration Test

import os
import tempfile

from pathlib import Path
from getpass import getpass

from backend.database.auth_db import AuthDB
from backend.auth.otp_service import OTPService


def main():

    print("=" * 55)

    print("DISASTERGUARD AI - LIVE OTP TEST")

    print("=" * 55)

    approved_emails = [

        email.strip().lower()

        for email in os.getenv(
            "APPROVED_NOTIFICATION_EMAILS", ""
        ).split(",")

        if email.strip()

    ]

    if not approved_emails:

        print("ERROR: No approved email configured.")

        return 1

    email = approved_emails[0]

    print("\nThis test sends one real verification email.")

    print("Recipient: First approved email in .env")

    print("No disaster alert will be sent.")

    confirmation = input(
        "\nType YES to continue: "
    ).strip()

    if confirmation != "YES":

        print("Test cancelled.")

        return 0

    with tempfile.TemporaryDirectory() as temp_dir:

        db = AuthDB(
            Path(temp_dir) / "live_auth_test.db"
        )

        db.initialize_database()

        service = OTPService(database=db)

        print("\n[1/5] Sending verification email...")

        result = service.send_otp(
            email=email,
            client_ip="local-integration-test"
        )

        if not result["success"]:

            print("FAIL:", result["reason"])

            return 1

        print("PASS: OTP email submitted successfully.")

        print("\n[2/5] Verify received OTP")

        print("Check your Gmail inbox or spam folder.")

        otp = getpass(
            "Enter the six-digit OTP: "
        ).strip()

        verified = service.verify_otp(
            email=email,
            otp=otp,
            client_ip="local-integration-test"
        )

        if not verified["success"]:

            print("FAIL:", verified["reason"])

            return 1

        print("PASS: Email verified successfully.")

        token = verified["session_token"]

        print("\n[3/5] Validate session")

        session = service.get_session(token)

        if not session or session["email"] != email:

            print("FAIL: Invalid session.")

            return 1

        print("PASS: Secure session created.")

        print("\n[4/5] Test OTP replay prevention")

        replay = service.verify_otp(
            email=email,
            otp=otp,
            client_ip="local-integration-test"
        )

        if replay["success"]:

            print("FAIL: OTP was reused.")

            return 1

        print("PASS: Used OTP cannot be reused.")

        print("\n[5/5] Test logout")

        service.logout(token)

        if service.get_session(token) is not None:

            print("FAIL: Session remains active.")

            return 1

        print("PASS: Session invalidated.")

    print("\n" + "=" * 55)

    print("LIVE OTP INTEGRATION TEST COMPLETED")

    print("Passed: 5/5")

    print("Failed: 0")

    print("Temporary database cleaned up.")

    print("=" * 55)

    return 0


if __name__ == "__main__":

    raise SystemExit(main())
