# DisasterGuard AI - Email Notification Service
# Supports Gmail SMTP and Brevo HTTPS API

import os
import ssl
import smtplib
import logging
import certifi
import requests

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

        self.provider = os.getenv(
            "EMAIL_PROVIDER", "smtp"
        ).strip().lower()

        self.sender_name = os.getenv(
            "EMAIL_SENDER_NAME",
            "DisasterGuard AI"
        )

        # Gmail SMTP configuration

        self.smtp_host = os.getenv(
            "SMTP_HOST",
            "smtp.gmail.com"
        )

        self.smtp_port = int(
            os.getenv("SMTP_PORT", "587")
        )

        self.email = os.getenv(
            "SMTP_EMAIL", ""
        ).strip()

        self.password = os.getenv(
            "SMTP_PASSWORD", ""
        ).replace(" ", "")

        # Brevo HTTPS API configuration

        self.brevo_api_key = os.getenv(
            "BREVO_API_KEY", ""
        ).strip()

        self.brevo_sender_email = os.getenv(
            "BREVO_SENDER_EMAIL", ""
        ).strip()

    # ==========================================
    # CHECK CONFIGURATION
    # ==========================================

    def get_status(self):

        if self.provider == "brevo":

            return {
                "enabled": self.enabled,
                "configured": bool(
                    self.brevo_api_key
                    and self.brevo_sender_email
                ),
                "provider": "Brevo HTTPS API"
            }

        if self.provider == "smtp":

            return {
                "enabled": self.enabled,
                "configured": bool(
                    self.email and self.password
                ),
                "provider": "Gmail SMTP",
                "smtp_host": self.smtp_host,
                "smtp_port": self.smtp_port
            }

        return {
            "enabled": self.enabled,
            "configured": False,
            "provider": "Unsupported provider"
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

        if not self.get_status()["configured"]:

            return {
                "success": False,
                "message": "Email configuration is incomplete."
            }

        if self.provider == "brevo":

            return self.send_brevo_email(
                recipient,
                subject,
                message
            )

        if self.provider == "smtp":

            return self.send_smtp_email(
                recipient,
                subject,
                message
            )

        return {
            "success": False,
            "message": "Unsupported email provider."
        }

    # ==========================================
    # BREVO HTTPS EMAIL
    # ==========================================

    def send_brevo_email(
        self,
        recipient,
        subject,
        message
    ):

        url = "https://api.brevo.com/v3/smtp/email"

        headers = {
            "accept": "application/json",
            "api-key": self.brevo_api_key,
            "content-type": "application/json"
        }

        payload = {
            "sender": {
                "name": self.sender_name,
                "email": self.brevo_sender_email
            },
            "to": [
                {
                    "email": recipient
                }
            ],
            "subject": subject,
            "textContent": message
        }

        try:

            response = requests.post(
                url,
                headers=headers,
                json=payload,
                timeout=(5, 20),
                verify=certifi.where(),
                allow_redirects=False
            )

            if response.status_code == 201:

                result = response.json()

                if result.get("messageId"):

                    return {
                        "success": True,
                        "recipient": recipient,
                        "subject": subject,
                        "provider": "Brevo HTTPS API",
                        "message_id": result["messageId"],
                        "message": "Email accepted by Brevo."
                    }

            logger.warning(
                "Brevo email request failed: HTTP %s",
                response.status_code
            )

            return {
                "success": False,
                "message": "Email provider rejected the request."
            }

        except requests.RequestException as error:

            logger.error(
                "Brevo connection error: %s",
                type(error).__name__
            )

            return {
                "success": False,
                "message": "Email provider connection failed."
            }

        except ValueError:

            return {
                "success": False,
                "message": "Invalid email provider response."
            }

    # ==========================================
    # GMAIL SMTP EMAIL
    # ==========================================

    def send_smtp_email(
        self,
        recipient,
        subject,
        message
    ):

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
                "provider": "Gmail SMTP",
                "message": "Email accepted by SMTP server."
            }

        except smtplib.SMTPAuthenticationError:

            return {
                "success": False,
                "message": "Gmail authentication failed."
            }

        except (smtplib.SMTPException, OSError) as error:

            logger.error(
                "SMTP email error: %s",
                type(error).__name__
            )

            return {
                "success": False,
                "message": "Email connection or delivery failed."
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