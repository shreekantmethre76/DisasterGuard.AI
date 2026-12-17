
import os
import sqlite3

from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from contextlib import contextmanager
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parents[3]

load_dotenv(BASE_DIR / ".env")


BUDGET_DB_PATH = (
    BASE_DIR
    / "data"
    / "cache"
    / "national"
    / "api_budget.db"
)


class NationalAPIBudget:

    def __init__(
        self,
        db_path=None,
        daily_limit=None
    ):

        self.db_path = Path(
            db_path or BUDGET_DB_PATH
        )

        self.daily_limit = int(

            daily_limit

            if daily_limit is not None

            else os.getenv(
                "NATIONAL_WEATHER_DAILY_LOCATION_LIMIT",
                "1600"
            )

        )

        if self.daily_limit <= 0:

            raise ValueError(
                "Daily limit must be positive."
            )

    @contextmanager
    def connection(self):

        self.db_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        conn = sqlite3.connect(
            str(self.db_path),
            timeout=30
        )

        conn.row_factory = sqlite3.Row

        try:

            yield conn

            conn.commit()

        except Exception:

            conn.rollback()

            raise

        finally:

            conn.close()

    def initialize_database(self):

        with self.connection() as conn:

            conn.execute(
                "PRAGMA journal_mode=WAL"
            )

            conn.execute("""
                CREATE TABLE IF NOT EXISTS api_usage (

                    usage_date TEXT NOT NULL,

                    provider TEXT NOT NULL,

                    locations_used INTEGER NOT NULL
                    DEFAULT 0,

                    batches_reserved INTEGER NOT NULL
                    DEFAULT 0,

                    PRIMARY KEY (
                        usage_date,
                        provider
                    )

                )
            """)

    @staticmethod
    def current_date():

        return datetime.now(

            ZoneInfo("Asia/Kolkata")

        ).date().isoformat()

    def get_usage(
        self,
        provider="open_meteo_weather"
    ):

        self.initialize_database()

        today = self.current_date()

        with self.connection() as conn:

            row = conn.execute("""
                SELECT
                    locations_used,
                    batches_reserved

                FROM api_usage

                WHERE usage_date = ?
                AND provider = ?

            """, (
                today,
                provider
            )).fetchone()

        used = int(
            row["locations_used"]
        ) if row else 0

        batches = int(
            row["batches_reserved"]
        ) if row else 0

        return {

            "date": today,

            "timezone": "Asia/Kolkata",

            "provider": provider,

            "daily_location_limit":
                self.daily_limit,

            "locations_used": used,

            "remaining_locations": max(

                0,
                self.daily_limit - used

            ),

            "batches_reserved": batches,

            "usage_percentage": round(

                used / self.daily_limit * 100,

                2

            ),

            "budget_exhausted": (
                used >= self.daily_limit
            )

        }

    def can_request(
        self,
        location_count,
        provider="open_meteo_weather"
    ):

        self.validate_count(location_count)

        usage = self.get_usage(provider)

        return (

            location_count

            <= usage["remaining_locations"]

        )

    @staticmethod
    def validate_count(location_count):

        if (
            type(location_count) is not int
            or location_count <= 0
        ):

            raise ValueError(
                "Location count must be "
                "a positive integer."
            )

    def reserve_request(
        self,
        location_count,
        provider="open_meteo_weather"
    ):

        self.validate_count(location_count)

        self.initialize_database()

        today = self.current_date()

        with self.connection() as conn:

            # Prevent simultaneous requests
            # from exceeding the budget.

            conn.execute(
                "BEGIN IMMEDIATE"
            )

            conn.execute("""
                INSERT OR IGNORE INTO api_usage (

                    usage_date,

                    provider,

                    locations_used,

                    batches_reserved

                )

                VALUES (?, ?, 0, 0)

            """, (
                today,
                provider
            ))

            row = conn.execute("""
                SELECT locations_used

                FROM api_usage

                WHERE usage_date = ?

                AND provider = ?

            """, (
                today,
                provider
            )).fetchone()

            used = int(
                row["locations_used"]
            )

            if (
                used + location_count
                > self.daily_limit
            ):

                return {

                    "allowed": False,

                    "requested_locations":
                        location_count,

                    "locations_used": used,

                    "remaining_locations": max(

                        0,
                        self.daily_limit - used

                    ),

                    "reason":
                        "Daily location budget exceeded."

                }

            conn.execute("""
                UPDATE api_usage

                SET

                    locations_used =
                        locations_used + ?,

                    batches_reserved =
                        batches_reserved + 1

                WHERE usage_date = ?

                AND provider = ?

            """, (
                location_count,
                today,
                provider
            ))

            new_usage = used + location_count

        return {

            "allowed": True,

            "requested_locations":
                location_count,

            "locations_used": new_usage,

            "remaining_locations": (

                self.daily_limit - new_usage

            ),

            "reason":
                "Location budget reserved."

        }


national_api_budget = NationalAPIBudget()
