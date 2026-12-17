# DisasterGuard AI - SMS Service Test

import os
import time

from backend.notifications.sms_service import sms_service


def main():

    print("=" * 55)
    print("DISASTERGUARD AI - SMS SERVICE TEST")
    print("=" * 55)

    status = sms_service.get_status()

    print("\nSMS Service Status:")

    for key, value in status.items():

        print(f"{key}: {value}")

    recipient = os.getenv(
        "TEST_RECIPIENT_PHONE"
    )

    if not recipient:

        print("\nFAILED: Test recipient is missing.")

        return 1

    print("\nSending test SMS...")

    result = sms_service.send_test_sms(
        recipient
    )

    print("\nResult:")

    for key, value in result.items():

        print(f"{key}: {value}")

    if not result["success"]:

        print("\nSMS SERVICE TEST FAILED")

        return 1

    message_sid = result["message_sid"]

    print("\nSMS REQUEST ACCEPTED")

    print("\nChecking delivery status...")

    for attempt in range(6):

        time.sleep(5)

        delivery = sms_service.get_delivery_status(
            message_sid
        )

        if not delivery["success"]:

            print(delivery["message"])

            continue

        current_status = delivery["delivery_status"]

        print(
            f"Attempt {attempt + 1}: "
            f"{current_status}"
        )

        if current_status == "delivered":

            print("\nSMS DELIVERY TEST PASSED")

            return 0

        if current_status in {
            "failed",
            "undelivered",
            "canceled"
        }:

            print(
                "Error code:",
                delivery.get("error_code")
            )

            print("\nSMS DELIVERY TEST FAILED")

            return 1

    print("\nSMS submitted successfully.")

    print("Final delivery has not been confirmed.")

    print("Check your mobile and Twilio message logs.")

    return 2


if __name__ == "__main__":

    raise SystemExit(main())