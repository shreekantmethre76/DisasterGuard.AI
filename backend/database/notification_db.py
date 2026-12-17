
import json
import math
import re
import sqlite3

from pathlib import Path
from datetime import datetime, timezone
from contextlib import contextmanager


BASE_DIR = Path(__file__).resolve().parents[2]

DATABASE_PATH = BASE_DIR / "data" / "notifications.db"

DISASTER_TYPES = {
    "flood",
    "earthquake",
    "cyclone",
    "landslide"
}


class NotificationDB:

    def __init__(self, db_path=DATABASE_PATH):

        self.db_path = Path(db_path)

        self.db_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

    @staticmethod
    def current_time():

        return datetime.now(timezone.utc).isoformat()

    @contextmanager
    def connect(self):

        connection = sqlite3.connect(
            self.db_path,
            timeout=30
        )

        connection.row_factory = sqlite3.Row

        connection.execute("PRAGMA foreign_keys = ON")

        try:

            yield connection
            connection.commit()

        except Exception:

            connection.rollback()
            raise

        finally:

            connection.close()

    def initialize_database(self):

        with self.connect() as conn:

            conn.execute("PRAGMA journal_mode = WAL")

            conn.execute("""
                CREATE TABLE IF NOT EXISTS subscribers (

                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    name TEXT NOT NULL,
                    email TEXT,
                    phone TEXT,

                    location_name TEXT NOT NULL,

                    latitude REAL NOT NULL,
                    longitude REAL NOT NULL,

                    disaster_types TEXT NOT NULL,

                    forecast_days INTEGER NOT NULL DEFAULT 7,

                    email_enabled INTEGER NOT NULL DEFAULT 0,
                    sms_enabled INTEGER NOT NULL DEFAULT 0,

                    active INTEGER NOT NULL DEFAULT 1,

                    consent_at TEXT NOT NULL,
                    created_at TEXT NOT NULL

                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS notification_history (

                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    subscriber_id INTEGER NOT NULL,

                    disaster_type TEXT NOT NULL,

                    alert_key TEXT NOT NULL,

                    channel TEXT NOT NULL,

                    subject TEXT,
                    message TEXT NOT NULL,

                    status TEXT NOT NULL DEFAULT 'pending',

                    provider_id TEXT,
                    error_message TEXT,

                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,

                    FOREIGN KEY (subscriber_id)
                        REFERENCES subscribers(id),

                    UNIQUE (
                        subscriber_id,
                        alert_key,
                        channel
                    )

                )
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_active_subscribers
                ON subscribers(active)
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_notification_history
                ON notification_history(subscriber_id, created_at)
            """)

        return {
            "success": True,
            "database": str(self.db_path)
        }

    @staticmethod
    def format_subscriber(row):

        if row is None:
            return None

        subscriber = dict(row)

        subscriber["disaster_types"] = json.loads(
            subscriber["disaster_types"]
        )

        for field in [
            "email_enabled",
            "sms_enabled",
            "active"
        ]:

            subscriber[field] = bool(subscriber[field])

        return subscriber

    def add_subscriber(
        self,
        name,
        location_name,
        latitude,
        longitude,
        disaster_types,
        email=None,
        phone=None,
        email_enabled=False,
        sms_enabled=False,
        forecast_days=7,
        consent=False
    ):

        if consent is not True:

            raise ValueError(
                "Notification consent is required."
            )

        name = name.strip()
        location_name = location_name.strip()

        if not name or not location_name:

            raise ValueError(
                "Name and location are required."
            )

        latitude = float(latitude)
        longitude = float(longitude)

        if not math.isfinite(latitude):

            raise ValueError("Invalid latitude.")

        if not math.isfinite(longitude):

            raise ValueError("Invalid longitude.")

        if not -90 <= latitude <= 90:

            raise ValueError("Invalid latitude.")

        if not -180 <= longitude <= 180:

            raise ValueError("Invalid longitude.")

        if type(forecast_days) is not int:

            raise ValueError("Forecast days must be an integer.")

        if not 1 <= forecast_days <= 7:

            raise ValueError(
                "Forecast days must be between 1 and 7."
            )

        if not isinstance(disaster_types, (list, tuple)):

            raise ValueError("Disaster types must be a list.")

        disaster_types = sorted(set(
            item.strip().lower()
            for item in disaster_types
        ))

        if not disaster_types:

            raise ValueError(
                "Select at least one disaster type."
            )

        if not set(disaster_types).issubset(DISASTER_TYPES):

            raise ValueError("Invalid disaster type.")

        email = email.strip() if email else None
        phone = phone.strip() if phone else None

        if email_enabled:

            if not email or not re.fullmatch(
                r"[^@\s]+@[^@\s]+\.[^@\s]+",
                email
            ):

                raise ValueError("Valid email is required.")

        if sms_enabled:

            if not phone or not re.fullmatch(
                r"\+[1-9]\d{7,14}",
                phone
            ):

                raise ValueError(
                    "Phone must use international format."
                )

        if not email_enabled and not sms_enabled:

            raise ValueError(
                "Enable at least one notification channel."
            )

        now = self.current_time()

        with self.connect() as conn:

            cursor = conn.execute("""
                INSERT INTO subscribers (

                    name,
                    email,
                    phone,
                    location_name,
                    latitude,
                    longitude,
                    disaster_types,
                    forecast_days,
                    email_enabled,
                    sms_enabled,
                    active,
                    consent_at,
                    created_at

                )

                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

            """, (

                name,
                email,
                phone,
                location_name,
                latitude,
                longitude,
                json.dumps(disaster_types),
                forecast_days,
                int(email_enabled),
                int(sms_enabled),
                1,
                now,
                now

            ))

            subscriber_id = cursor.lastrowid

        return self.get_subscriber(subscriber_id)

    def get_subscriber(self, subscriber_id):

        with self.connect() as conn:

            row = conn.execute("""
                SELECT *
                FROM subscribers
                WHERE id = ?
            """, (subscriber_id,)).fetchone()

        return self.format_subscriber(row)

    def get_active_subscribers(self):

        with self.connect() as conn:

            rows = conn.execute("""
                SELECT *
                FROM subscribers
                WHERE active = 1
                ORDER BY id
            """).fetchall()

        return [
            self.format_subscriber(row)
            for row in rows
        ]

    def deactivate_subscriber(self, subscriber_id):

        with self.connect() as conn:

            cursor = conn.execute("""
                UPDATE subscribers
                SET active = 0
                WHERE id = ?
            """, (subscriber_id,))

            return cursor.rowcount > 0

    def notification_exists(
        self,
        subscriber_id,
        alert_key,
        channel
    ):

        with self.connect() as conn:

            row = conn.execute("""
                SELECT id
                FROM notification_history
                WHERE subscriber_id = ?
                AND alert_key = ?
                AND channel = ?
            """, (
                subscriber_id,
                alert_key,
                channel
            )).fetchone()

        return row is not None

    def create_notification(
        self,
        subscriber_id,
        disaster_type,
        alert_key,
        channel,
        message,
        subject=None
    ):

        if disaster_type not in DISASTER_TYPES:

            raise ValueError("Invalid disaster type.")

        if channel not in {"email", "sms"}:

            raise ValueError("Invalid notification channel.")

        if not alert_key.strip() or not message.strip():

            raise ValueError(
                "Alert key and message are required."
            )

        now = self.current_time()

        with self.connect() as conn:

            cursor = conn.execute("""
                INSERT INTO notification_history (

                    subscriber_id,
                    disaster_type,
                    alert_key,
                    channel,
                    subject,
                    message,
                    status,
                    created_at,
                    updated_at

                )

                SELECT ?, ?, ?, ?, ?, ?, ?, ?, ?

                FROM subscribers

                WHERE id = ?
                AND active = 1
                AND (
                    (? = 'email' AND email_enabled = 1)
                    OR
                    (? = 'sms' AND sms_enabled = 1)
                )

                ON CONFLICT (
                    subscriber_id,
                    alert_key,
                    channel
                )

                DO NOTHING

            """, (

                subscriber_id,
                disaster_type,
                alert_key,
                channel,
                subject,
                message,
                "pending",
                now,
                now,
                subscriber_id,
                channel,
                channel

            ))

            if cursor.rowcount == 0:

                return None

            return cursor.lastrowid

    def update_notification_status(
        self,
        notification_id,
        status,
        provider_id=None,
        error_message=None
    ):

        allowed_statuses = {
            "pending",
            "submitted",
            "delivered",
            "failed",
            "skipped"
        }

        if status not in allowed_statuses:

            raise ValueError(
                "Invalid notification status."
            )

        with self.connect() as conn:

            cursor = conn.execute("""
                UPDATE notification_history

                SET status = ?,
                    provider_id = COALESCE(?, provider_id),
                    error_message = ?,
                    updated_at = ?

                WHERE id = ?

            """, (

                status,
                provider_id,
                error_message,
                self.current_time(),
                notification_id

            ))

            return cursor.rowcount > 0

    def get_notification_history(
        self,
        subscriber_id,
        limit=50
    ):

        limit = max(1, min(int(limit), 200))

        with self.connect() as conn:

            rows = conn.execute("""
                SELECT *
                FROM notification_history

                WHERE subscriber_id = ?

                ORDER BY id DESC

                LIMIT ?

            """, (
                subscriber_id,
                limit
            )).fetchall()

        return [dict(row) for row in rows]

    def get_database_status(self):

        with self.connect() as conn:

            total_subscribers = conn.execute("""
                SELECT COUNT(*)
                FROM subscribers
            """).fetchone()[0]

            active_subscribers = conn.execute("""
                SELECT COUNT(*)
                FROM subscribers
                WHERE active = 1
            """).fetchone()[0]

            total_notifications = conn.execute("""
                SELECT COUNT(*)
                FROM notification_history
            """).fetchone()[0]

            delivered_notifications = conn.execute("""
                SELECT COUNT(*)
                FROM notification_history
                WHERE status = 'delivered'
            """).fetchone()[0]

        return {

            "database": str(self.db_path),

            "total_subscribers": total_subscribers,

            "active_subscribers": active_subscribers,

            "total_notifications": total_notifications,

            "delivered_notifications": delivered_notifications

        }


notification_db = NotificationDB()


if __name__ == "__main__":

    result = notification_db.initialize_database()

    print("=" * 55)
    print("DISASTERGUARD AI - NOTIFICATION DATABASE")
    print("=" * 55)

    print("\nDatabase initialized:", result["success"])

    print("\nDatabase Status:")

    for key, value in notification_db.get_database_status().items():

        print(f"{key}: {value}")

    print("\nDATABASE INITIALIZATION SUCCESSFUL")
