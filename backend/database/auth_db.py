
# DisasterGuard AI - Authentication Database

import sqlite3
import time
import hmac

from pathlib import Path
from contextlib import contextmanager


BASE_DIR = Path(__file__).resolve().parents[2]

DEFAULT_DB_PATH = BASE_DIR / "data" / "auth.db"


class AuthDB:

    def __init__(self, db_path=None):

        self.db_path = Path(
            db_path or DEFAULT_DB_PATH
        )

        self.db_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

    @staticmethod
    def current_time():

        return int(time.time())

    @staticmethod
    def normalize_email(email):

        return email.strip().lower()

    @contextmanager
    def connection(self):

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

    # ==========================================
    # INITIALIZE DATABASE
    # ==========================================

    def initialize_database(self):

        with self.connection() as conn:

            conn.execute("PRAGMA journal_mode=WAL")

            conn.executescript("""

                CREATE TABLE IF NOT EXISTS email_otps (

                    email TEXT PRIMARY KEY,

                    otp_hash TEXT NOT NULL,

                    created_at INTEGER NOT NULL,

                    expires_at INTEGER NOT NULL,

                    attempts INTEGER NOT NULL DEFAULT 0,

                    used INTEGER NOT NULL DEFAULT 0

                );

                CREATE TABLE IF NOT EXISTS auth_sessions (

                    token_hash TEXT PRIMARY KEY,

                    email TEXT NOT NULL,

                    created_at INTEGER NOT NULL,

                    expires_at INTEGER NOT NULL

                );

                CREATE TABLE IF NOT EXISTS auth_rate_limits (

                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    scope TEXT NOT NULL,

                    identifier TEXT NOT NULL,

                    created_at INTEGER NOT NULL

                );

                CREATE INDEX IF NOT EXISTS
                    idx_auth_sessions_email

                ON auth_sessions(email);

                CREATE INDEX IF NOT EXISTS
                    idx_auth_sessions_expiry

                ON auth_sessions(expires_at);

                CREATE INDEX IF NOT EXISTS
                    idx_auth_rate_limits_lookup

                ON auth_rate_limits(
                    scope,
                    identifier,
                    created_at
                );

            """)

    # ==========================================
    # STORE OTP
    # ==========================================

    def save_otp(
        self,
        email,
        otp_hash,
        expiry_seconds=300,
        resend_seconds=60
    ):

        email = self.normalize_email(email)

        now = self.current_time()

        with self.connection() as conn:

            conn.execute("BEGIN IMMEDIATE")

            existing = conn.execute("""

                SELECT created_at
                FROM email_otps
                WHERE email = ?

            """, (email,)).fetchone()

            if existing:

                elapsed = now - existing["created_at"]

                if elapsed < resend_seconds:

                    return {
                        "success": False,
                        "reason": "cooldown",
                        "retry_after": (
                            resend_seconds - elapsed
                        )
                    }

            conn.execute("""

                INSERT INTO email_otps (

                    email,
                    otp_hash,
                    created_at,
                    expires_at,
                    attempts,
                    used

                )

                VALUES (?, ?, ?, ?, 0, 0)

                ON CONFLICT(email) DO UPDATE SET

                    otp_hash = excluded.otp_hash,

                    created_at = excluded.created_at,

                    expires_at = excluded.expires_at,

                    attempts = 0,

                    used = 0

            """, (

                email,

                otp_hash,

                now,

                now + expiry_seconds

            ))

        return {
            "success": True,
            "expires_in": expiry_seconds
        }

    # ==========================================
    # VERIFY AND CONSUME OTP
    # ==========================================

    def verify_otp(
        self,
        email,
        candidate_hash,
        max_attempts=5
    ):

        email = self.normalize_email(email)

        now = self.current_time()

        with self.connection() as conn:

            conn.execute("BEGIN IMMEDIATE")

            record = conn.execute("""

                SELECT *
                FROM email_otps
                WHERE email = ?

            """, (email,)).fetchone()

            if not record:

                return {
                    "success": False,
                    "reason": "not_found"
                }

            if record["used"]:

                return {
                    "success": False,
                    "reason": "already_used"
                }

            if record["expires_at"] <= now:

                return {
                    "success": False,
                    "reason": "expired"
                }

            if record["attempts"] >= max_attempts:

                return {
                    "success": False,
                    "reason": "attempt_limit"
                }

            valid = hmac.compare_digest(

                record["otp_hash"],

                candidate_hash

            )

            if not valid:

                attempts = record["attempts"] + 1

                conn.execute("""

                    UPDATE email_otps

                    SET attempts = ?

                    WHERE email = ?

                """, (attempts, email))

                return {

                    "success": False,

                    "reason": "invalid_otp",

                    "attempts_remaining": max(
                        0,
                        max_attempts - attempts
                    )

                }

            conn.execute("""

                UPDATE email_otps

                SET used = 1

                WHERE email = ?

            """, (email,))

            return {
                "success": True
            }

    # ==========================================
    # INVALIDATE OTP
    # ==========================================

    def invalidate_otp(self, email, otp_hash):

        email = self.normalize_email(email)

        with self.connection() as conn:

            conn.execute("""

                UPDATE email_otps

                SET used = 1

                WHERE email = ?
                AND otp_hash = ?

            """, (email, otp_hash))

    # ==========================================
    # CREATE SESSION
    # ==========================================

    def create_session(
        self,
        email,
        token_hash,
        expiry_seconds=86400
    ):

        email = self.normalize_email(email)

        now = self.current_time()

        with self.connection() as conn:

            conn.execute("""

                INSERT INTO auth_sessions (

                    token_hash,
                    email,
                    created_at,
                    expires_at

                )

                VALUES (?, ?, ?, ?)

            """, (

                token_hash,

                email,

                now,

                now + expiry_seconds

            ))

        return {

            "email": email,

            "expires_at": now + expiry_seconds

        }

    # ==========================================
    # GET VALID SESSION
    # ==========================================

    def get_session(self, token_hash):

        now = self.current_time()

        with self.connection() as conn:

            record = conn.execute("""

                SELECT email, created_at, expires_at

                FROM auth_sessions

                WHERE token_hash = ?

                AND expires_at > ?

            """, (token_hash, now)).fetchone()

        return dict(record) if record else None

    # ==========================================
    # DELETE SESSION / LOGOUT
    # ==========================================

    def delete_session(self, token_hash):

        with self.connection() as conn:

            cursor = conn.execute("""

                DELETE FROM auth_sessions

                WHERE token_hash = ?

            """, (token_hash,))

            return cursor.rowcount > 0

    # ==========================================
    # ATOMIC RATE LIMITING
    # ==========================================

    def reserve_request(
        self,
        scope,
        identifier,
        max_requests,
        window_seconds
    ):

        if max_requests < 1 or window_seconds < 1:

            raise ValueError(
                "Invalid rate limit settings."
            )

        now = self.current_time()

        cutoff = now - window_seconds

        with self.connection() as conn:

            conn.execute("BEGIN IMMEDIATE")

            record = conn.execute("""

                SELECT

                    COUNT(*) AS request_count,

                    MIN(created_at) AS oldest_request

                FROM auth_rate_limits

                WHERE scope = ?

                AND identifier = ?

                AND created_at > ?

            """, (

                scope,

                identifier,

                cutoff

            )).fetchone()

            if record["request_count"] >= max_requests:

                retry_after = (

                    record["oldest_request"]

                    + window_seconds

                    - now

                )

                return {

                    "allowed": False,

                    "retry_after": max(1, retry_after)

                }

            conn.execute("""

                INSERT INTO auth_rate_limits (

                    scope,
                    identifier,
                    created_at

                )

                VALUES (?, ?, ?)

            """, (

                scope,

                identifier,

                now

            ))

        return {

            "allowed": True,

            "remaining": (

                max_requests

                - record["request_count"]

                - 1

            )

        }

    # ==========================================
    # CLEANUP EXPIRED RECORDS
    # ==========================================

    def cleanup_expired(self):

        now = self.current_time()

        with self.connection() as conn:

            otps = conn.execute("""

                DELETE FROM email_otps

                WHERE expires_at <= ?

                AND created_at <= ?

            """, (now, now - 86400)).rowcount

            sessions = conn.execute("""

                DELETE FROM auth_sessions

                WHERE expires_at <= ?

            """, (now,)).rowcount

            rate_limits = conn.execute("""

                DELETE FROM auth_rate_limits

                WHERE created_at <= ?

            """, (now - 86400,)).rowcount

        return {

            "expired_otps_removed": otps,

            "expired_sessions_removed": sessions,

            "old_rate_limits_removed": rate_limits

        }

    # ==========================================
    # DATABASE STATUS
    # ==========================================

    def get_database_status(self):

        now = self.current_time()

        with self.connection() as conn:

            active_otps = conn.execute("""

                SELECT COUNT(*)

                FROM email_otps

                WHERE expires_at > ?

                AND used = 0

            """, (now,)).fetchone()[0]

            active_sessions = conn.execute("""

                SELECT COUNT(*)

                FROM auth_sessions

                WHERE expires_at > ?

            """, (now,)).fetchone()[0]

        return {

            "status": "ready",

            "active_otps": active_otps,

            "active_sessions": active_sessions

        }


auth_db = AuthDB()
