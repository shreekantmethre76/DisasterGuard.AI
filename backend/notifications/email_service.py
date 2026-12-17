# DisasterGuard AI - Email Notification Service

import os
import ssl
import smtplib
import logging
import certifi

from pathlib import Path
from email.message import EmailMessage
from email.utils import formataddr
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")

logger = logging.getLogger(__name__)


class EmailService:

    def __init__(self):

        self.enabled = (
            os.getenv("EMAIL_ENABLED", "false").lower()
            == "true"
        )

        self.smtp_host = os.getenv(
            "SMTP_HOST",
            "smtp.gmail.com"
        )

        self.smtp_port = int(
            os.getenv("SMTP_PORT", "587")
        )

        self.email = os.getenv("SMTP_EMAIL", "")

        self.password = os.getenv(
            "SMTP_PASSWORD", ""
        ).replace(" ", "")

        self.sender_name = os.getenv(
            "EMAIL_SENDER_NAME",
            "DisasterGuard AI"
        )

    # ==========================================
    # CHECK CONFIGURATION
    # ==========================================

    def get_status(self):

        return {
            "enabled": self.enabled,
            "configured": bool(
                self.email and self.password
            ),
            "provider": "Gmail SMTP",
            "smtp_host": self.smtp_host,
            "smtp_port": self.smtp_port
        }

    # ==========================================
    # SEND EMAIL
    # ==========================================

    def send_email(
        self,
        recipient,
        subject,
        message
    ):

        if not self.enabled:

            return {
                "success": False,
                "message": "Email notifications are disabled."
            }

        if not self.email or not self.password:

            return {
                "success": False,
                "message": "Email configuration is incomplete."
            }

        try:

            email_message = EmailMessage()

            email_message["From"] = formataddr(
                (self.sender_name, self.email)
            )

            email_message["To"] = recipient

            email_message["Subject"] = subject

            email_message.set_content(message)

            context = ssl.create_default_context(
    cafile=certifi.where()
)

            with smtplib.SMTP(
                self.smtp_host,
                self.smtp_port,
                timeout=30
            ) as server:

                server.ehlo()

                server.starttls(context=context)

                server.ehlo()

                server.login(
                    self.email,
                    self.password
                )

                refused = server.send_message(
                    email_message
                )

                if refused:

                    return {
                        "success": False,
                        "message": "Recipient was refused."
                    }

            return {
                "success": True,
                "recipient": recipient,
                "subject": subject,
                "message": "Email accepted by SMTP server."
            }

        except smtplib.SMTPAuthenticationError:

            return {
                "success": False,
                "message": (
                    "Gmail authentication failed. "
                    "Check your email and App Password."
                )
            }

        except (smtplib.SMTPException, OSError) as error:

            logger.error(
                "Email delivery error: %s",
                type(error).__name__
            )

            return {
                "success": False,
                "message": (
                    "Email provider connection "
                    "or delivery failed."
                )
            }

        except ValueError:

            return {
                "success": False,
                "message": "Invalid email message or address."
            }

    # ==========================================
    # SEND TEST NOTIFICATION
    # ==========================================

    def send_test_email(self, recipient):

        subject = "DisasterGuard AI - Test Notification"

        message = """
Hello,

Welcome to DisasterGuard AI!

This is a test notification from our disaster
monitoring and assessment system.

Supported disaster types:

- Flood
- Earthquake
- Cyclone
- Landslide

If you received this email, the email notification
service is working.

This is only a test message.
No disaster has been detected by this notification.

DisasterGuard AI
Disaster Monitoring and Assessment System

Educational and experimental system.
Not an official disaster warning service.
"""

        return self.send_email(
            recipient=recipient,
            subject=subject,
            message=message
        )


# Shared email service

email_service = EmailService()