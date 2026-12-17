
# DisasterGuard AI - OTP Authentication Tests

import os
import re
import unittest
import tempfile

from pathlib import Path
from unittest.mock import patch, Mock

from backend.database.auth_db import AuthDB
from backend.auth.otp_service import OTPService


class TestOTPService(unittest.TestCase):

    def setUp(self):

        self.temp_dir = tempfile.TemporaryDirectory()

        db_path = Path(
            self.temp_dir.name
        ) / "test_auth.db"

        self.db = AuthDB(db_path)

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

        self.ip = "127.0.0.1"

        self.env = patch.dict(os.environ, {

            "AUTH_SECRET_KEY": "test-secret-key-" * 5,

            "AUTH_OTP_EXPIRY_MINUTES": "5",

            "AUTH_OTP_MAX_ATTEMPTS": "5",

            "AUTH_OTP_RESEND_SECONDS": "60",

            "AUTH_SESSION_EXPIRY_HOURS": "24",

            "AUTH_PUBLIC_ENABLED": "false",

            "APPROVED_NOTIFICATION_EMAILS": self.email

        })

        self.env.start()

        self.addCleanup(self.env.stop)

        self.addCleanup(self.temp_dir.cleanup)

    def request_otp(self):

        result = self.service.send_otp(
            self.email,
            self.ip
        )

        self.assertTrue(result["success"])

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

    # TEST 1 - OTP generation

    def test_01_otp_generation(self):

        for _ in range(100):

            otp = self.service.generate_otp()

            self.assertEqual(len(otp), 6)

            self.assertTrue(otp.isdigit())

    # TEST 2 - OTP hashing

    def test_02_otp_hashing(self):

        otp = "123456"

        hashed = self.service.hash_otp(
            self.email, otp
        )

        self.assertEqual(len(hashed), 64)

        self.assertNotEqual(hashed, otp)

        self.assertNotEqual(
            hashed,
            self.service.hash_otp(
                "other@example.com", otp
            )
        )

    # TEST 3 - Email delivery

    def test_03_send_otp(self):

        otp = self.request_otp()

        self.assertEqual(len(otp), 6)

        self.mailer.send_email.assert_called_once()

    # TEST 4 - Correct OTP

    def test_04_correct_otp(self):

        otp = self.request_otp()

        result = self.service.verify_otp(
            self.email, otp, self.ip
        )

        self.assertTrue(result["success"])

        self.assertEqual(
            result["email"], self.email
        )

        self.assertIn("session_token", result)

    # TEST 5 - Incorrect OTP

    def test_05_incorrect_otp(self):

        otp = self.request_otp()

        wrong_otp = (
            "000000" if otp != "000000"
            else "111111"
        )

        result = self.service.verify_otp(
            self.email, wrong_otp, self.ip
        )

        self.assertFalse(result["success"])

        self.assertEqual(
            result["reason"], "invalid_otp"
        )

    # TEST 6 - OTP expiry

    def test_06_expired_otp(self):

        otp = self.request_otp()

        with self.db.connection() as conn:

            conn.execute("""
                UPDATE email_otps
                SET expires_at = 0
                WHERE email = ?
            """, (self.email,))

        result = self.service.verify_otp(
            self.email, otp, self.ip
        )

        self.assertFalse(result["success"])

        self.assertEqual(
            result["reason"], "expired"
        )

    # TEST 7 - OTP replay prevention

    def test_07_otp_replay(self):

        otp = self.request_otp()

        first = self.service.verify_otp(
            self.email, otp, self.ip
        )

        second = self.service.verify_otp(
            self.email, otp, self.ip
        )

        self.assertTrue(first["success"])

        self.assertFalse(second["success"])

        self.assertEqual(
            second["reason"], "already_used"
        )

    # TEST 8 - Maximum attempts

    def test_08_maximum_attempts(self):

        otp = self.request_otp()

        wrong_otp = (
            "000000" if otp != "000000"
            else "111111"
        )

        for _ in range(5):

            result = self.service.verify_otp(
                self.email,
                wrong_otp,
                self.ip
            )

            self.assertFalse(result["success"])

        result = self.service.verify_otp(
            self.email, otp, self.ip
        )

        self.assertFalse(result["success"])

        self.assertEqual(
            result["reason"], "attempt_limit"
        )

    # TEST 9 - Resend cooldown

    def test_09_resend_cooldown(self):

        self.request_otp()

        result = self.service.send_otp(
            self.email, self.ip
        )

        self.assertFalse(result["success"])

        self.assertEqual(
            result["reason"], "cooldown"
        )

        self.mailer.send_email.assert_called_once()

    # TEST 10 - Session validation

    def test_10_session_validation(self):

        otp = self.request_otp()

        result = self.service.verify_otp(
            self.email, otp, self.ip
        )

        session = self.service.get_session(
            result["session_token"]
        )

        self.assertIsNotNone(session)

        self.assertEqual(
            session["email"], self.email
        )

    # TEST 11 - Invalid session

    def test_11_invalid_session(self):

        session = self.service.get_session(
            "invalid-session-token-" * 3
        )

        self.assertIsNone(session)

    # TEST 12 - Session expiry

    def test_12_session_expiry(self):

        session = self.service.create_session(
            self.email
        )

        token = session["session_token"]

        with self.db.connection() as conn:

            conn.execute("""
                UPDATE auth_sessions
                SET expires_at = 0
            """)

        self.assertIsNone(
            self.service.get_session(token)
        )

    # TEST 13 - Logout

    def test_13_logout(self):

        session = self.service.create_session(
            self.email
        )

        token = session["session_token"]

        self.assertTrue(
            self.service.logout(token)
        )

        self.assertIsNone(
            self.service.get_session(token)
        )

    # TEST 14 - Unapproved email

    def test_14_unapproved_email(self):

        result = self.service.send_otp(
            "unapproved@example.com",
            self.ip
        )

        self.assertFalse(result["success"])

        self.assertEqual(
            result["reason"],
            "recipient_not_allowed"
        )

        self.mailer.send_email.assert_not_called()

    # TEST 15 - Email failure

    def test_15_email_failure(self):

        self.mailer.send_email.return_value = {
            "success": False
        }

        result = self.service.send_otp(
            self.email, self.ip
        )

        self.assertFalse(result["success"])

        self.assertEqual(
            result["reason"], "email_failed"
        )

        status = self.db.get_database_status()

        self.assertEqual(
            status["active_otps"], 0
        )

    # TEST 16 - Request rate limiting

    def test_16_rate_limiting(self):

        for _ in range(5):

            result = self.service.check_rate_limits(
                self.email,
                self.ip,
                action="send"
            )

            self.assertTrue(result["allowed"])

        result = self.service.check_rate_limits(
            self.email,
            self.ip,
            action="send"
        )

        self.assertFalse(result["allowed"])

    # TEST 17 - Invalid OTP format

    def test_17_invalid_otp_format(self):

        result = self.service.verify_otp(
            self.email,
            "abc123",
            self.ip
        )

        self.assertFalse(result["success"])

        self.assertEqual(
            result["reason"], "invalid_format"
        )

    # TEST 18 - Hashed session storage

    def test_18_hashed_session_storage(self):

        session = self.service.create_session(
            self.email
        )

        token = session["session_token"]

        with self.db.connection() as conn:

            stored = conn.execute("""
                SELECT token_hash
                FROM auth_sessions
            """).fetchone()["token_hash"]

        self.assertNotEqual(stored, token)

        self.assertEqual(
            stored,
            self.service.hash_session_token(token)
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)
