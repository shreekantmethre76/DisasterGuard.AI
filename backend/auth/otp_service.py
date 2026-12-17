
# DisasterGuard AI - Email OTP Authentication Service

import os
import re
import hmac
import hashlib
import secrets

from pathlib import Path
from dotenv import load_dotenv

from backend.database.auth_db import auth_db
from backend.notifications.email_service import email_service


BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")


class OTPService:

    def __init__(self, database=None, mailer=None):

        self.db = database or auth_db
        self.mailer = mailer or email_service

    # ==========================================
    # CONFIGURATION
    # ==========================================

    def get_settings(self):

        return {

            "otp_expiry_seconds": int(
                os.getenv("AUTH_OTP_EXPIRY_MINUTES", "5")
            ) * 60,

            "max_attempts": int(
                os.getenv("AUTH_OTP_MAX_ATTEMPTS", "5")
            ),

            "resend_seconds": int(
                os.getenv("AUTH_OTP_RESEND_SECONDS", "60")
            ),

            "session_expiry_seconds": int(
                os.getenv("AUTH_SESSION_EXPIRY_HOURS", "24")
            ) * 3600,

            "public_enabled": os.getenv(
                "AUTH_PUBLIC_ENABLED", "false"
            ).lower() == "true",

            "cookie_secure": os.getenv(
                "AUTH_COOKIE_SECURE", "false"
            ).lower() == "true"

        }

    def get_secret(self):

        secret = os.getenv("AUTH_SECRET_KEY", "").strip()

        if len(secret) < 32:

            raise RuntimeError(
                "AUTH_SECRET_KEY is missing or too short."
            )

        return secret.encode("utf-8")

    # ==========================================
    # EMAIL VALIDATION
    # ==========================================

    def validate_email(self, email):

        if not isinstance(email, str):

            raise ValueError("Invalid email address.")

        email = email.strip().lower()

        if len(email) > 254:

            raise ValueError("Email address is too long.")

        pattern = r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"

        if not re.fullmatch(pattern, email):

            raise ValueError("Invalid email address.")

        return email

    def recipient_allowed(self, email):

        settings = self.get_settings()

        if settings["public_enabled"]:

            return True

        approved = {

            item.strip().lower()

            for item in os.getenv(
                "APPROVED_NOTIFICATION_EMAILS", ""
            ).split(",")

            if item.strip()

        }

        return email in approved

    # ==========================================
    # OTP GENERATION AND HASHING
    # ==========================================

    @staticmethod
    def generate_otp():

        return f"{secrets.randbelow(1000000):06d}"

    def hash_otp(self, email, otp):

        email = self.validate_email(email)

        message = f"otp:{email}:{otp}".encode("utf-8")

        return hmac.new(

            self.get_secret(),

            message,

            hashlib.sha256

        ).hexdigest()

    @staticmethod
    def hash_session_token(token):

        return hashlib.sha256(
            token.encode("utf-8")
        ).hexdigest()

    # ==========================================
    # RATE LIMITING
    # ==========================================

    def check_rate_limits(self, email, client_ip, action):

        if action == "send":

            rules = [

                ("otp_send_global", "global", 50, 86400),

                ("otp_send_ip", client_ip, 10, 3600),

                ("otp_send_email", email, 5, 3600)

            ]

        elif action == "verify":

            rules = [

                ("otp_verify_ip", client_ip, 30, 900),

                ("otp_verify_email", email, 10, 900)

            ]

        else:

            raise ValueError("Invalid authentication action.")

        for scope, identifier, maximum, window in rules:

            result = self.db.reserve_request(

                scope=scope,

                identifier=identifier,

                max_requests=maximum,

                window_seconds=window

            )

            if not result["allowed"]:

                return {

                    "allowed": False,

                    "retry_after": result["retry_after"]

                }

        return {"allowed": True}

    # ==========================================
    # SEND OTP EMAIL
    # ==========================================

    def send_otp(self, email, client_ip="unknown"):

        email = self.validate_email(email)

        settings = self.get_settings()

        if not self.recipient_allowed(email):

            return {

                "success": False,

                "reason": "recipient_not_allowed",

                "message": (
                    "Email verification is currently "
                    "restricted to approved test users."
                )

            }

        self.get_secret()

        self.db.cleanup_expired()

        rate_limit = self.check_rate_limits(

            email,

            client_ip,

            action="send"

        )

        if not rate_limit["allowed"]:

            return {

                "success": False,

                "reason": "rate_limit",

                "retry_after": rate_limit["retry_after"],

                "message": (
                    "Too many requests. Please try again later."
                )

            }

        otp = self.generate_otp()

        otp_hash = self.hash_otp(email, otp)

        saved = self.db.save_otp(

            email=email,

            otp_hash=otp_hash,

            expiry_seconds=settings["otp_expiry_seconds"],

            resend_seconds=settings["resend_seconds"]

        )

        if not saved["success"]:

            return {

                "success": False,

                "reason": saved["reason"],

                "retry_after": saved.get("retry_after", 60),

                "message": (
                    "Please wait before requesting another code."
                )

            }

        expiry_minutes = (
            settings["otp_expiry_seconds"] // 60
        )

        subject = "DisasterGuard AI - Email Verification Code"

        message = f"""
Hello,

Your DisasterGuard AI email verification code is:

{otp}

This code expires in {expiry_minutes} minutes.

Use this code to securely access your personal
disaster notification subscriptions.

Do not share this code with anyone.

If you did not request this code, you can ignore
this email.

Regards,
DisasterGuard AI

This is an authentication email, not a disaster alert.
""".strip()

        try:

            result = self.mailer.send_email(

                recipient=email,

                subject=subject,

                message=message

            )

        except Exception:

            self.db.invalidate_otp(email, otp_hash)

            return {

                "success": False,

                "reason": "email_failed",

                "message": "Unable to send verification email."

            }

        if not result.get("success", False):

            self.db.invalidate_otp(email, otp_hash)

            return {

                "success": False,

                "reason": "email_failed",

                "message": "Unable to send verification email."

            }

        return {

            "success": True,

            "message": "Verification code submitted by email.",

            "expires_in": settings["otp_expiry_seconds"],

            "resend_after": settings["resend_seconds"]

        }

    # ==========================================
    # VERIFY OTP
    # ==========================================

    def verify_otp(self, email, otp, client_ip="unknown"):

        email = self.validate_email(email)

        settings = self.get_settings()

        if not self.recipient_allowed(email):

            return {

                "success": False,

                "reason": "recipient_not_allowed"

            }

        if not isinstance(otp, str) or not re.fullmatch(
            r"[0-9]{6}", otp
        ):

            return {

                "success": False,

                "reason": "invalid_format",

                "message": "Enter a valid six-digit code."

            }

        rate_limit = self.check_rate_limits(

            email,

            client_ip,

            action="verify"

        )

        if not rate_limit["allowed"]:

            return {

                "success": False,

                "reason": "rate_limit",

                "retry_after": rate_limit["retry_after"],

                "message": "Too many verification attempts."

            }

        candidate_hash = self.hash_otp(email, otp)

        result = self.db.verify_otp(

            email=email,

            candidate_hash=candidate_hash,

            max_attempts=settings["max_attempts"]

        )

        if not result["success"]:

            return {

                "success": False,

                "reason": result["reason"],

                "message": (
                    "Verification failed. "
                    "Check your code or request a new one."
                )

            }

        session = self.create_session(email)

        return {

            "success": True,

            "message": "Email verified successfully.",

            "email": email,

            "session_token": session["session_token"],

            "expires_at": session["expires_at"]

        }

    # ==========================================
    # CREATE SECURE SESSION
    # ==========================================

    def create_session(self, email):

        email = self.validate_email(email)

        settings = self.get_settings()

        token = secrets.token_urlsafe(32)

        token_hash = self.hash_session_token(token)

        session = self.db.create_session(

            email=email,

            token_hash=token_hash,

            expiry_seconds=settings["session_expiry_seconds"]

        )

        return {

            "session_token": token,

            "email": email,

            "expires_at": session["expires_at"]

        }

    # ==========================================
    # GET SESSION
    # ==========================================

    def get_session(self, token):

        if not isinstance(token, str):

            return None

        if not 32 <= len(token) <= 128:

            return None

        token_hash = self.hash_session_token(token)

        session = self.db.get_session(token_hash)

        if not session:

            return None

        if not self.recipient_allowed(session["email"]):

            return None

        return session

    # ==========================================
    # LOGOUT
    # ==========================================

    def logout(self, token):

        if not isinstance(token, str):

            return False

        if not 32 <= len(token) <= 128:

            return False

        token_hash = self.hash_session_token(token)

        return self.db.delete_session(token_hash)

    # ==========================================
    # SERVICE STATUS
    # ==========================================

    def get_status(self):

        settings = self.get_settings()

        try:

            self.get_secret()

            secret_configured = True

        except RuntimeError:

            secret_configured = False

        return {

            "authentication_type": "email_otp",

            "secret_configured": secret_configured,

            "otp_length": 6,

            "otp_expiry_seconds": settings["otp_expiry_seconds"],

            "max_attempts": settings["max_attempts"],

            "resend_seconds": settings["resend_seconds"],

            "session_expiry_seconds": settings[
                "session_expiry_seconds"
            ],

            "public_enabled": settings["public_enabled"],

            "cookie_secure": settings["cookie_secure"],

            "password_required": False

        }


otp_service = OTPService()
