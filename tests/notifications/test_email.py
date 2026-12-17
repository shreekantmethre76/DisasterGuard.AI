import os

from backend.notifications.email_service import email_service


def main():

    print("=" * 55)
    print("DISASTERGUARD AI - EMAIL SERVICE TEST")
    print("=" * 55)

    status = email_service.get_status()

    print("\nEmail Service Status:")

    for key, value in status.items():

        print(f"{key}: {value}")

    recipient = os.getenv(
        "TEST_RECIPIENT_EMAIL"
    )

    if not recipient:

        print("\nFAILED: Test recipient is missing.")
        return 1

    print("\nSending test notification...")

    result = email_service.send_test_email(
        recipient
    )

    print("\nResult:")

    for key, value in result.items():

        print(f"{key}: {value}")

    if result["success"]:

        print("\nEMAIL SERVICE TEST PASSED")

        print("Check your inbox and spam folder.")

        return 0

    print("\nEMAIL SERVICE TEST FAILED")

    return 1


if __name__ == "__main__":

    raise SystemExit(main())