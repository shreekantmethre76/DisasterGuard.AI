
import json
import math
import sqlite3

from pathlib import Path
from datetime import datetime, timezone
from contextlib import contextmanager


BASE_DIR = Path(__file__).resolve().parents[3]

CACHE_DB_PATH = (
    BASE_DIR
    / "data"
    / "cache"
    / "national"
    / "national_cache.db"
)


class NationalCache:

    def __init__(self, db_path=None):

        self.db_path = Path(
            db_path or CACHE_DB_PATH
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
                CREATE TABLE IF NOT EXISTS national_cache (

                    cache_key TEXT PRIMARY KEY,

                    payload TEXT NOT NULL,

                    created_at REAL NOT NULL,

                    expires_at REAL NOT NULL

                )
            """)

    @staticmethod
    def current_timestamp():

        return datetime.now(
            timezone.utc
        ).timestamp()

    @staticmethod
    def format_timestamp(timestamp):

        return datetime.fromtimestamp(
            timestamp,
            timezone.utc
        ).isoformat()

    def set(
        self,
        cache_key,
        data,
        ttl_hours=12
    ):

        if not isinstance(cache_key, str):

            raise ValueError(
                "Cache key must be a string."
            )

        if not cache_key.strip():

            raise ValueError(
                "Cache key cannot be empty."
            )

        ttl_hours = float(ttl_hours)

        if (
            not math.isfinite(ttl_hours)
            or ttl_hours <= 0
        ):

            raise ValueError(
                "Cache TTL must be positive."
            )

        payload = json.dumps(
            data,
            ensure_ascii=False,
            allow_nan=False
        )

        self.initialize_database()

        created_at = self.current_timestamp()

        expires_at = (
            created_at
            + ttl_hours * 3600
        )

        with self.connection() as conn:

            conn.execute("""
                INSERT INTO national_cache (
                    cache_key,
                    payload,
                    created_at,
                    expires_at
                )

                VALUES (?, ?, ?, ?)

                ON CONFLICT(cache_key)

                DO UPDATE SET

                    payload = excluded.payload,

                    created_at = excluded.created_at,

                    expires_at = excluded.expires_at

            """, (
                cache_key,
                payload,
                created_at,
                expires_at
            ))

        return True

    def get(
        self,
        cache_key,
        allow_stale=False
    ):

        self.initialize_database()

        with self.connection() as conn:

            row = conn.execute("""
                SELECT *
                FROM national_cache
                WHERE cache_key = ?
            """, (
                cache_key,
            )).fetchone()

        if row is None:

            return None

        now = self.current_timestamp()

        is_expired = (
            now >= row["expires_at"]
        )

        if is_expired and not allow_stale:

            return None

        return {

            "cache_key": row["cache_key"],

            "data": json.loads(
                row["payload"]
            ),

            "cached_at": self.format_timestamp(
                row["created_at"]
            ),

            "expires_at": self.format_timestamp(
                row["expires_at"]
            ),

            "age_hours": round(

                max(
                    0,
                    now - row["created_at"]
                ) / 3600,

                4

            ),

            "is_expired": is_expired,

            "cache_status": (

                "stale"
                if is_expired
                else "fresh"

            )

        }

    def delete(self, cache_key):

        self.initialize_database()

        with self.connection() as conn:

            cursor = conn.execute("""
                DELETE FROM national_cache
                WHERE cache_key = ?
            """, (
                cache_key,
            ))

            return cursor.rowcount > 0

    def get_status(self):

        self.initialize_database()

        now = self.current_timestamp()

        with self.connection() as conn:

            row = conn.execute("""
                SELECT

                    COUNT(*) AS total_entries,

                    SUM(
                        CASE
                            WHEN expires_at > ?
                            THEN 1
                            ELSE 0
                        END
                    ) AS fresh_entries

                FROM national_cache

            """, (
                now,
            )).fetchone()

        total = int(
            row["total_entries"]
        )

        fresh = int(
            row["fresh_entries"] or 0
        )

        return {

            "storage": "SQLite",

            "total_entries": total,

            "fresh_entries": fresh,

            "expired_entries": total - fresh,

            "persistent_storage": True

        }


national_cache = NationalCache()
