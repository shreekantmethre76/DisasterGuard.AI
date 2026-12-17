# DisasterGuard AI - SMS Notification Service

import os
import re
import logging

from pathlib import Path
from dotenv import load_dotenv
from twilio.rest import Client
from twilio.base.exceptions import TwilioRestException
from requests.exceptions import RequestException


BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")

logger = logging.getLogger(__name__)


class SMSService:

    def __init__(self):

        self.enabled = (
            os.getenv("SMS_ENABLED", "false").lower()
            == "true"
        )

        self.account_sid = os.getenv(
            "TWILIO_ACCOUNT_SID", ""
        ).strip()

        self.auth_token = os.getenv(
            "TWILIO_AUTH_TOKEN", ""
        ).strip()

        self.sender_number = os.getenv(
            "TWILIO_PHONE_NUMBER", ""
        ).strip()

        self.client = None

    # ==========================================
    # CHECK CONFIGURATION
    # ==========================================

    def get_status(self):

        return {
            "enabled": self.enabled,
            "configured": bool(
                self.account_sid
                and self.auth_token
                and self.sender_number
            ),
            "provider": "Twilio",
            "sender_configured": bool(
                self.sender_number
            )
        }

    # ==========================================
    # INITIALIZE TWILIO CLIENT
    # ==========================================

    def get_client(self):

        if self.client is None:

            self.client = Client(
                self.account_sid,
                self.auth_token
            )

        return self.client

    # ==========================================
    # VALIDATE MOBILE NUMBER
    # ==========================================

    def validate_phone_number(self, phone_number):

        return bool(
            re.fullmatch(
                r"\+[1-9]\d{7,14}",
                str(phone_number).strip()
            )
        )

    # ==========================================
    # SEND SMS
    # ==========================================

    def send_sms(self, recipient, message):

        if not self.enabled:

            return {
                "success": False,
                "message": "SMS notifications are disabled."
            }

        if not self.get_status()["configured"]:

            return {
                "success": False,
                "message": "SMS configuration is incomplete."
            }

        if not self.validate_phone_number(recipient):

            return {
                "success": False,
                "message": (
                    "Invalid mobile number. "
                    "Use international format, such as +91."
                )
            }

        if not isinstance(message, str) or not message.strip():

            return {
                "success": False,
                "message": "SMS message cannot be empty."
            }

        try:

            client = self.get_client()

            response = client.messages.create(
                body=message.strip(),
                from_=self.sender_number,
                to=recipient.strip()
            )

            status = response.status

            success = status not in {
                "failed",
                "undelivered",
                "canceled"
            }

            return {
                "success": success,
                "message_sid": response.sid,
                "delivery_status": status,
                "recipient": recipient,
                "message": (
                    "SMS request submitted to Twilio."
                    if success
                    else "SMS request failed."
                )
            }

        except TwilioRestException as error:

            logger.error(
                "Twilio SMS error code: %s",
                error.code
            )

            return {
                "success": False,
                "error_code": error.code,
                "message": error.msg
            }

        except (RequestException, OSError) as error:

            logger.error(
                "SMS connection error: %s",
                type(error).__name__
            )

            return {
                "success": False,
                "message": "SMS provider connection failed."
            }

    # ==========================================
    # CHECK SMS DELIVERY STATUS
    # ==========================================

    def get_delivery_status(self, message_sid):

        try:

            response = (
                self.get_client()
                .messages(message_sid)
                .fetch()
            )

            return {
                "success": True,
                "message_sid": response.sid,
                "delivery_status": response.status,
                "error_code": response.error_code
            }

        except TwilioRestException as error:

            return {
                "success": False,
                "error_code": error.code,
                "message": error.msg
            }

        except (RequestException, OSError):

            return {
                "success": False,
                "message": "Unable to check delivery status."
            }

    # ==========================================
    # SEND TEST SMS
    # ==========================================

    def send_test_sms(self, recipient):

        message = (
            "DisasterGuard AI: SMS notification test. "
            "Your notification service is being tested. "
            "No disaster alert has been issued. "
            "Experimental system."
        )

        return self.send_sms(
            recipient=recipient,
            message=message
        )


# Shared SMS service

sms_service = SMSService()