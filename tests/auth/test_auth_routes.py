
# DisasterGuard AI - Authentication API Tests

import os
import re
import unittest
import tempfile

from pathlib import Path
from unittest.mock import Mock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.database.auth_db import AuthDB
from backend.auth.otp_service import OTPService

from backend.routes import auth_routes


class TestAuthRoutes(unittest.TestCase):

    def setUp(self):

        self.temp_dir = tempfile.TemporaryDirectory()

        self.addCleanup(self.temp_dir.cleanup)

        self.db = AuthDB(
            Path(self.temp_dir.name) / "test_auth.db"
        )

        self.db.initialize_database()

        self.mailer = Mock()

        self.mailer.send_email.return_value = {
            "success": True
        }

        self.service = OTPService(
            database=self.db,
            mailer=self.mailer
        )

        self.email = "test@example.com"

        self.origin = "http://127.0.0.1:8000"

        self.headers = {
            "Origin": self.origin,
            "Content-Type": "application/json"
        }

        self.env_patch = patch.dict(os.environ, {

            "AUTH_SECRET_KEY": "test-secret-key-" * 5,

            "AUTH_OTP_EXPIRY_MINUTES": "5",

            "AUTH_OTP_MAX_ATTEMPTS": "5",

            "AUTH_OTP_RESEND_SECONDS": "60",

            "AUTH_SESSION_EXPIRY_HOURS": "24",

            "AUTH_PUBLIC_ENABLED": "false",

            "AUTH_COOKIE_SECURE": "false",

            "AUTH_ALLOWED_ORIGIN": self.origin,

            "APPROVED_NOTIFICATION_EMAILS": self.email

        })

        self.env_patch.start()

        self.addCleanup(self.env_patch.stop)

        self.service_patch = patch.object(
            auth_routes,
            "otp_service",
            self.service
        )

        self.service_patch.start()

        self.addCleanup(self.service_patch.stop)

        app = FastAPI()

        app.include_router(auth_routes.router)

        self.client = TestClient(
            app,
            base_url=self.origin
        )

        self.addCleanup(self.client.close)

    # ==========================================
    # HELPER FUNCTIONS
    # ==========================================

    def request_otp(self):

        response = self.client.post(

            "/api/auth/send-otp",

            json={"email": self.email},

            headers=self.headers

        )

        self.assertEqual(response.status_code, 200)

        message = (
            self.mailer.send_email
            .call_args.kwargs["message"]
        )

        match = re.search(
            r"(?m)^[0-9]{6}$",
            message
        )

        self.assertIsNotNone(match)

        return match.group(0)

    def login(self):

        otp = self.request_otp()

        response = self.client.post(

            "/api/auth/verify-otp",

            json={
                "email": self.email,
                "otp": otp
            },

            headers=self.headers

        )

        self.assertEqual(response.status_code, 200)

        return response

    # ==========================================
    # TEST 1 - AUTHENTICATION STATUS
    # ==========================================

    def test_01_auth_status(self):

        response = self.client.get(
            "/api/auth/status"
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertTrue(
            data["authentication_available"]
        )

        self.assertFalse(
            data["password_required"]
        )

        self.assertEqual(
            data["authentication_type"],
            "email_otp"
        )

    # ==========================================
    # TEST 2 - UNAUTHORIZED ACCESS
    # ==========================================

    def test_02_unauthorized_access(self):

        response = self.client.get(
            "/api/auth/me"
        )

        self.assertEqual(response.status_code, 401)

    # ==========================================
    # TEST 3 - SEND OTP
    # ==========================================

    def test_03_send_otp(self):

        otp = self.request_otp()

        self.assertEqual(len(otp), 6)

        self.mailer.send_email.assert_called_once()

    # ==========================================
    # TEST 4 - INVALID EMAIL
    # ==========================================

    def test_04_invalid_email(self):

        response = self.client.post(

            "/api/auth/send-otp",

            json={"email": "invalid-email"},

            headers=self.headers

        )

        self.assertEqual(response.status_code, 422)

        self.mailer.send_email.assert_not_called()

    # ==========================================
    # TEST 5 - UNAPPROVED EMAIL
    # ==========================================

    def test_05_unapproved_email(self):

        response = self.client.post(

            "/api/auth/send-otp",

            json={"email": "other@example.com"},

            headers=self.headers

        )

        self.assertEqual(response.status_code, 403)

        self.mailer.send_email.assert_not_called()

    # ==========================================
    # TEST 6 - CORRECT OTP
    # ==========================================

    def test_06_correct_otp(self):

        response = self.login()

        data = response.json()

        self.assertTrue(data["authenticated"])

        self.assertEqual(
            data["user"]["email"],
            self.email
        )

        self.assertTrue(
            data["user"]["verified"]
        )

    # ==========================================
    # TEST 7 - INCORRECT OTP
    # ==========================================

    def test_07_incorrect_otp(self):

        otp = self.request_otp()

        wrong_otp = (
            "000000" if otp != "000000"
            else "111111"
        )

        response = self.client.post(

            "/api/auth/verify-otp",

            json={
                "email": self.email,
                "otp": wrong_otp
            },

            headers=self.headers

        )

        self.assertEqual(response.status_code, 400)

        self.assertNotIn(
            auth_routes.COOKIE_NAME,
            self.client.cookies
        )

    # ==========================================
    # TEST 8 - SECURE COOKIE ATTRIBUTES
    # ==========================================

    def test_08_cookie_attributes(self):

        response = self.login()

        cookie = response.headers[
            "set-cookie"
        ].lower()

        self.assertIn("httponly", cookie)

        self.assertIn("samesite=strict", cookie)

        self.assertIn("max-age=86400", cookie)

        self.assertIn("path=/", cookie)

    # ==========================================
    # TEST 9 - SESSION TOKEN NOT EXPOSED
    # ==========================================

    def test_09_token_not_exposed(self):

        response = self.login()

        self.assertNotIn(
            "session_token",
            response.json()
        )

        token = self.client.cookies.get(
            auth_routes.COOKIE_NAME
        )

        self.assertIsNotNone(token)

        self.assertNotIn(
            token,
            response.text
        )

    # ==========================================
    # TEST 10 - CURRENT USER
    # ==========================================

    def test_10_current_user(self):

        self.login()

        response = self.client.get(
            "/api/auth/me"
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.json()["user"]["email"],
            self.email
        )

        self.assertEqual(
            response.headers["cache-control"],
            "no-store"
        )

    # ==========================================
    # TEST 11 - LOGOUT
    # ==========================================

    def test_11_logout(self):

        self.login()

        token = self.client.cookies.get(
            auth_routes.COOKIE_NAME
        )

        response = self.client.post(

            "/api/auth/logout",

            json={},

            headers=self.headers

        )

        self.assertEqual(response.status_code, 200)

        self.assertFalse(
            response.json()["authenticated"]
        )

        self.assertIsNone(
            self.service.get_session(token)
        )

        response = self.client.get(
            "/api/auth/me"
        )

        self.assertEqual(response.status_code, 401)

    # ==========================================
    # TEST 12 - OTP REPLAY PREVENTION
    # ==========================================

    def test_12_otp_replay(self):

        otp = self.request_otp()

        payload = {
            "email": self.email,
            "otp": otp
        }

        first = self.client.post(

            "/api/auth/verify-otp",

            json=payload,

            headers=self.headers

        )

        second = self.client.post(

            "/api/auth/verify-otp",

            json=payload,

            headers=self.headers

        )

        self.assertEqual(first.status_code, 200)

        self.assertEqual(second.status_code, 400)

    # ==========================================
    # TEST 13 - RESEND COOLDOWN
    # ==========================================

    def test_13_resend_cooldown(self):

        self.request_otp()

        response = self.client.post(

            "/api/auth/send-otp",

            json={"email": self.email},

            headers=self.headers

        )

        self.assertEqual(response.status_code, 429)

        self.assertIn(
            "retry-after",
            response.headers
        )

    # ==========================================
    # TEST 14 - INVALID ORIGIN
    # ==========================================

    def test_14_invalid_origin(self):

        response = self.client.post(

            "/api/auth/send-otp",

            json={"email": self.email},

            headers={
                "Origin": "https://untrusted.example"
            }

        )

        self.assertEqual(response.status_code, 403)

        self.mailer.send_email.assert_not_called()

    # ==========================================
    # TEST 15 - MISSING ORIGIN
    # ==========================================

    def test_15_missing_origin(self):

        response = self.client.post(

            "/api/auth/send-otp",

            json={"email": self.email}

        )

        self.assertEqual(response.status_code, 403)

    # ==========================================
    # TEST 16 - CROSS-ORIGIN LOGOUT
    # ==========================================

    def test_16_cross_origin_logout(self):

        self.login()

        response = self.client.post(

            "/api/auth/logout",

            json={},

            headers={
                "Origin": "https://untrusted.example"
            }

        )

        self.assertEqual(response.status_code, 403)

        response = self.client.get(
            "/api/auth/me"
        )

        self.assertEqual(response.status_code, 200)

    # ==========================================
    # TEST 17 - EXPIRED SESSION
    # ==========================================

    def test_17_expired_session(self):

        self.login()

        with self.db.connection() as conn:

            conn.execute("""
                UPDATE auth_sessions
                SET expires_at = 0
            """)

        response = self.client.get(
            "/api/auth/me"
        )

        self.assertEqual(response.status_code, 401)

    # ==========================================
    # TEST 18 - UNSAFE PUBLIC CONFIGURATION
    # ==========================================

    def test_18_unsafe_public_configuration(self):

        with patch.dict(os.environ, {

            "AUTH_PUBLIC_ENABLED": "true",

            "AUTH_COOKIE_SECURE": "false"

        }):

            response = self.client.post(

                "/api/auth/send-otp",

                json={"email": self.email},

                headers=self.headers

            )

            self.assertEqual(
                response.status_code,
                503
            )

    # ==========================================
    # TEST 19 - PRODUCTION SECURE COOKIE
    # ==========================================

    def test_19_production_secure_cookie(self):

        with patch.dict(os.environ, {

            "AUTH_PUBLIC_ENABLED": "true",

            "AUTH_COOKIE_SECURE": "true",

            "AUTH_ALLOWED_ORIGIN":
                "https://disasterguard.example"

        }):

            app = FastAPI()

            app.include_router(auth_routes.router)

            headers = {
                "Origin":
                    "https://disasterguard.example"
            }

            with TestClient(
                app,
                base_url="https://disasterguard.example"
            ) as client:

                response = client.post(

                    "/api/auth/send-otp",

                    json={"email": self.email},

                    headers=headers

                )

                self.assertEqual(
                    response.status_code, 200
                )

                message = (
                    self.mailer.send_email
                    .call_args.kwargs["message"]
                )

                otp = re.search(
                    r"(?m)^[0-9]{6}$",
                    message
                ).group(0)

                response = client.post(

                    "/api/auth/verify-otp",

                    json={
                        "email": self.email,
                        "otp": otp
                    },

                    headers=headers

                )

                self.assertEqual(
                    response.status_code, 200
                )

                cookie = response.headers[
                    "set-cookie"
                ].lower()

                self.assertIn("secure", cookie)

                self.assertIn("httponly", cookie)

                response = client.get(
                    "/api/auth/me"
                )

                self.assertEqual(
                    response.status_code, 200
                )

    # ==========================================
    # TEST 20 - EMAIL PROVIDER FAILURE
    # ==========================================

    def test_20_email_provider_failure(self):

        self.mailer.send_email.return_value = {
            "success": False
        }

        response = self.client.post(

            "/api/auth/send-otp",

            json={"email": self.email},

            headers=self.headers

        )

        self.assertEqual(response.status_code, 503)


if __name__ == "__main__":

    unittest.main(verbosity=2)
