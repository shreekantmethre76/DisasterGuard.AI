
# DisasterGuard AI - Personal Notification API Tests

import os
import unittest
import tempfile

from pathlib import Path
from unittest.mock import patch, Mock

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.database.auth_db import AuthDB
from backend.database.notification_db import NotificationDB
from backend.auth.otp_service import OTPService

from backend.routes import auth_routes
from backend.routes import notification_routes


class TestNotificationRoutes(unittest.TestCase):

    def setUp(self):

        self.temp_dir = tempfile.TemporaryDirectory()

        self.addCleanup(self.temp_dir.cleanup)

        directory = Path(self.temp_dir.name)

        self.auth_db = AuthDB(
            directory / "auth_test.db"
        )

        self.auth_db.initialize_database()

        self.notification_db = NotificationDB(
            directory / "notification_test.db"
        )

        self.notification_db.initialize_database()

        self.auth_service = OTPService(
            database=self.auth_db,
            mailer=Mock()
        )

        self.email_a = "usera@example.com"
        self.email_b = "userb@example.com"

        self.origin = "http://127.0.0.1:8000"

        self.headers = {
            "Origin": self.origin,
            "Content-Type": "application/json"
        }

        env_patch = patch.dict(os.environ, {

            "AUTH_SECRET_KEY": "test-secret-key-" * 5,

            "AUTH_PUBLIC_ENABLED": "false",

            "AUTH_COOKIE_SECURE": "false",

            "AUTH_ALLOWED_ORIGIN": self.origin,

            "AUTH_SESSION_EXPIRY_HOURS": "24",

            "APPROVED_NOTIFICATION_EMAILS":
                f"{self.email_a},{self.email_b}",

            "MAX_TOTAL_ACTIVE_SUBSCRIPTIONS": "20",

            "AUTO_NOTIFICATION_ENABLED": "false",

            "EMAIL_ENABLED": "true"

        })

        env_patch.start()

        self.addCleanup(env_patch.stop)

        auth_patch = patch.object(
            auth_routes,
            "otp_service",
            self.auth_service
        )

        auth_patch.start()

        self.addCleanup(auth_patch.stop)

        db_patch = patch.object(
            notification_routes,
            "notification_db",
            self.notification_db
        )

        db_patch.start()

        self.addCleanup(db_patch.stop)

        scheduler = Mock()

        scheduler.get_status.return_value = {

            "enabled": True,

            "running": True,

            "interval_minutes": 30,

            "dry_run": True,

            "next_run_at": None,

            "last_completed_at": None

        }

        scheduler_patch = patch.object(
            notification_routes,
            "notification_scheduler",
            scheduler
        )

        scheduler_patch.start()

        self.addCleanup(scheduler_patch.stop)

        app = FastAPI()

        app.include_router(auth_routes.router)

        app.include_router(notification_routes.router)

        self.client_a = TestClient(
            app,
            base_url=self.origin
        )

        self.client_b = TestClient(
            app,
            base_url=self.origin
        )

        self.guest = TestClient(
            app,
            base_url=self.origin
        )

        self.addCleanup(self.client_a.close)
        self.addCleanup(self.client_b.close)
        self.addCleanup(self.guest.close)

        # Create isolated authenticated sessions.
        # OTP verification was tested previously.

        self.login(self.client_a, self.email_a)

        self.login(self.client_b, self.email_b)

    # ==========================================
    # HELPERS
    # ==========================================

    def login(self, client, email):

        session = self.auth_service.create_session(
            email
        )

        client.cookies.set(

            auth_routes.COOKIE_NAME,

            session["session_token"]

        )

    def payload(self, **changes):

        data = {

            "name": "Test User",

            "location_name": "Bengaluru",

            "latitude": 12.9716,

            "longitude": 77.5946,

            "disaster_types": [

                "flood",

                "earthquake",

                "cyclone",

                "landslide"

            ],

            "forecast_days": 7,

            "email_enabled": True,

            "sms_enabled": False,

            "consent": True

        }

        data.update(changes)

        return data

    def create_subscription(self, client, **changes):

        response = client.post(

            "/api/notifications/subscribe",

            json=self.payload(**changes),

            headers=self.headers

        )

        self.assertEqual(
            response.status_code,
            201,
            response.text
        )

        return response.json()["subscription"]

    # ==========================================
    # TEST 1 - GUEST ACCESS PROTECTION
    # ==========================================

    def test_01_guest_access(self):

        endpoints = [

            "/api/notifications/status",

            "/api/notifications/subscriptions",

            "/api/notifications/history?subscriber_id=1"

        ]

        for endpoint in endpoints:

            response = self.guest.get(endpoint)

            self.assertEqual(
                response.status_code, 401
            )

    # ==========================================
    # TEST 2 - GUEST CANNOT SUBSCRIBE
    # ==========================================

    def test_02_guest_subscribe(self):

        response = self.guest.post(

            "/api/notifications/subscribe",

            json=self.payload(),

            headers=self.headers

        )

        self.assertEqual(response.status_code, 401)

    # ==========================================
    # TEST 3 - CREATE SUBSCRIPTION
    # ==========================================

    def test_03_create_subscription(self):

        subscription = self.create_subscription(
            self.client_a
        )

        self.assertEqual(
            subscription["email"],
            self.email_a
        )

        self.assertTrue(subscription["active"])

    # ==========================================
    # TEST 4 - EMAIL SPOOFING PREVENTION
    # ==========================================

    def test_04_email_spoofing(self):

        response = self.client_a.post(

            "/api/notifications/subscribe",

            json=self.payload(email=self.email_b),

            headers=self.headers

        )

        self.assertEqual(response.status_code, 422)

    # ==========================================
    # TEST 5 - PERSONAL SUBSCRIPTION LIST
    # ==========================================

    def test_05_personal_subscriptions(self):

        self.create_subscription(self.client_a)

        self.create_subscription(self.client_b)

        response = self.client_a.get(
            "/api/notifications/subscriptions"
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(
            data["total_subscriptions"], 1
        )

        self.assertEqual(
            data["subscriptions"][0]["email"],
            self.email_a
        )

    # ==========================================
    # TEST 6 - SAME LOCATION, DIFFERENT USERS
    # ==========================================

    def test_06_different_users_same_location(self):

        first = self.create_subscription(
            self.client_a
        )

        second = self.create_subscription(
            self.client_b
        )

        self.assertNotEqual(
            first["id"], second["id"]
        )

    # ==========================================
    # TEST 7 - DUPLICATE SUBSCRIPTION
    # ==========================================

    def test_07_duplicate_subscription(self):

        self.create_subscription(self.client_a)

        response = self.client_a.post(

            "/api/notifications/subscribe",

            json=self.payload(),

            headers=self.headers

        )

        self.assertEqual(response.status_code, 409)

    # ==========================================
    # TEST 8 - PERSONAL SUBSCRIPTION LIMIT
    # ==========================================

    def test_08_personal_limit(self):

        for index in range(5):

            self.create_subscription(

                self.client_a,

                location_name=f"Location {index}",

                latitude=12.0 + index * 0.1

            )

        response = self.client_a.post(

            "/api/notifications/subscribe",

            json=self.payload(latitude=15.0),

            headers=self.headers

        )

        self.assertEqual(response.status_code, 409)

        # Another user can still subscribe.

        self.create_subscription(self.client_b)

    # ==========================================
    # TEST 9 - GLOBAL CAPACITY LIMIT
    # ==========================================

    def test_09_global_limit(self):

        with patch.dict(os.environ, {

            "MAX_TOTAL_ACTIVE_SUBSCRIPTIONS": "1"

        }):

            self.create_subscription(self.client_a)

            response = self.client_b.post(

                "/api/notifications/subscribe",

                json=self.payload(),

                headers=self.headers

            )

            self.assertEqual(
                response.status_code, 503
            )

    # ==========================================
    # TEST 10 - PERSONAL NOTIFICATION HISTORY
    # ==========================================

    def test_10_own_history(self):

        subscription = self.create_subscription(
            self.client_a
        )

        subscriber_id = subscription["id"]

        notification_id = (
            self.notification_db.create_notification(

                subscriber_id=subscriber_id,

                disaster_type="flood",

                alert_key="test-alert-001",

                channel="email",

                subject="Test notification",

                message="Simulated test message."

            )
        )

        self.assertIsNotNone(notification_id)

        response = self.client_a.get(

            "/api/notifications/history",

            params={"subscriber_id": subscriber_id}

        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.json()["total_records"], 1
        )

    # ==========================================
    # TEST 11 - CROSS-USER HISTORY PROTECTION
    # ==========================================

    def test_11_other_user_history(self):

        subscription = self.create_subscription(
            self.client_a
        )

        response = self.client_b.get(

            "/api/notifications/history",

            params={
                "subscriber_id": subscription["id"]
            }

        )

        self.assertEqual(response.status_code, 404)

    # ==========================================
    # TEST 12 - UNSUBSCRIBE OWN SUBSCRIPTION
    # ==========================================

    def test_12_own_unsubscribe(self):

        subscription = self.create_subscription(
            self.client_a
        )

        response = self.client_a.post(

            "/api/notifications/unsubscribe",

            json={
                "subscriber_id": subscription["id"]
            },

            headers=self.headers

        )

        self.assertEqual(response.status_code, 200)

        self.assertFalse(response.json()["active"])

        stored = self.notification_db.get_subscriber(
            subscription["id"]
        )

        self.assertFalse(stored["active"])

    # ==========================================
    # TEST 13 - CROSS-USER UNSUBSCRIBE PROTECTION
    # ==========================================

    def test_13_other_user_unsubscribe(self):

        subscription = self.create_subscription(
            self.client_a
        )

        response = self.client_b.post(

            "/api/notifications/unsubscribe",

            json={
                "subscriber_id": subscription["id"]
            },

            headers=self.headers

        )

        self.assertEqual(response.status_code, 404)

        stored = self.notification_db.get_subscriber(
            subscription["id"]
        )

        self.assertTrue(stored["active"])

    # ==========================================
    # TEST 14 - REPEATED UNSUBSCRIBE
    # ==========================================

    def test_14_repeated_unsubscribe(self):

        subscription = self.create_subscription(
            self.client_a
        )

        for _ in range(2):

            response = self.client_a.post(

                "/api/notifications/unsubscribe",

                json={
                    "subscriber_id": subscription["id"]
                },

                headers=self.headers

            )

            self.assertEqual(
                response.status_code, 200
            )

            self.assertFalse(
                response.json()["active"]
            )

    # ==========================================
    # TEST 15 - INVALID COORDINATES
    # ==========================================

    def test_15_invalid_coordinates(self):

        response = self.client_a.post(

            "/api/notifications/subscribe",

            json=self.payload(latitude=100),

            headers=self.headers

        )

        self.assertEqual(response.status_code, 422)

    # ==========================================
    # TEST 16 - INVALID DISASTER TYPE
    # ==========================================

    def test_16_invalid_disaster(self):

        response = self.client_a.post(

            "/api/notifications/subscribe",

            json=self.payload(
                disaster_types=["invalid"]
            ),

            headers=self.headers

        )

        self.assertEqual(response.status_code, 422)

    # ==========================================
    # TEST 17 - CONSENT REQUIRED
    # ==========================================

    def test_17_consent_required(self):

        response = self.client_a.post(

            "/api/notifications/subscribe",

            json=self.payload(consent=False),

            headers=self.headers

        )

        self.assertEqual(response.status_code, 422)

    # ==========================================
    # TEST 18 - SMS DISABLED
    # ==========================================

    def test_18_sms_disabled(self):

        response = self.client_a.post(

            "/api/notifications/subscribe",

            json=self.payload(sms_enabled=True),

            headers=self.headers

        )

        self.assertEqual(response.status_code, 422)

    # ==========================================
    # TEST 19 - INVALID FORECAST DAYS
    # ==========================================

    def test_19_invalid_forecast_days(self):

        response = self.client_a.post(

            "/api/notifications/subscribe",

            json=self.payload(forecast_days=10),

            headers=self.headers

        )

        self.assertEqual(response.status_code, 422)

    # ==========================================
    # TEST 20 - CROSS-ORIGIN SUBSCRIPTION
    # ==========================================

    def test_20_cross_origin_subscribe(self):

        response = self.client_a.post(

            "/api/notifications/subscribe",

            json=self.payload(),

            headers={
                "Origin": "https://untrusted.example"
            }

        )

        self.assertEqual(response.status_code, 403)

    # ==========================================
    # TEST 21 - CROSS-ORIGIN UNSUBSCRIBE
    # ==========================================

    def test_21_cross_origin_unsubscribe(self):

        subscription = self.create_subscription(
            self.client_a
        )

        response = self.client_a.post(

            "/api/notifications/unsubscribe",

            json={
                "subscriber_id": subscription["id"]
            },

            headers={
                "Origin": "https://untrusted.example"
            }

        )

        self.assertEqual(response.status_code, 403)

    # ==========================================
    # TEST 22 - PERSONAL STATUS PRIVACY
    # ==========================================

    def test_22_personal_status(self):

        self.create_subscription(self.client_a)

        self.create_subscription(self.client_b)

        response = self.client_a.get(
            "/api/notifications/status"
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(
            data["database"]["active_subscribers"], 1
        )

        self.assertNotIn(
            "total_subscribers",
            data["database"]
        )

        self.assertEqual(
            data["user"]["email"], self.email_a
        )

        self.assertEqual(
            response.headers["cache-control"],
            "no-store"
        )

    # ==========================================
    # TEST 23 - LOGOUT PROTECTION
    # ==========================================

    def test_23_logout_protection(self):

        self.create_subscription(self.client_a)

        response = self.client_a.post(

            "/api/auth/logout",

            json={},

            headers=self.headers

        )

        self.assertEqual(response.status_code, 200)

        response = self.client_a.get(
            "/api/notifications/subscriptions"
        )

        self.assertEqual(response.status_code, 401)

    # ==========================================
    # TEST 24 - EXPIRED SESSION
    # ==========================================

    def test_24_expired_session(self):

        with self.auth_db.connection() as conn:

            conn.execute("""
                UPDATE auth_sessions
                SET expires_at = 0
            """)

        response = self.client_a.get(
            "/api/notifications/subscriptions"
        )

        self.assertEqual(response.status_code, 401)

    # ==========================================
    # TEST 25 - NONEXISTENT SUBSCRIPTION
    # ==========================================

    def test_25_nonexistent_subscription(self):

        response = self.client_a.get(

            "/api/notifications/history",

            params={"subscriber_id": 99999}

        )

        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":

    unittest.main(verbosity=2)
