
import os
import time

from datetime import datetime, timezone
from threading import Lock
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

from apscheduler.schedulers.background import (
    BackgroundScheduler
)

from backend.services.national.national_refresh_service import (
    national_refresh_service
)


load_dotenv()


class NationalScheduler:

    JOB_ID = "national_disaster_refresh_job"

    TIMEZONE = ZoneInfo("Asia/Kolkata")

    def __init__(
        self,
        refresh_service=None,
        scheduler_factory=None
    ):

        self.refresh_service = (
            refresh_service
            or national_refresh_service
        )

        self.scheduler_factory = (
            scheduler_factory
            or BackgroundScheduler
        )

        self.scheduler = None

        self.lifecycle_lock = Lock()

        self.job_lock = Lock()

        self.last_started_at = None

        self.last_completed_at = None

        self.last_cycle_status = None

        self.last_cycle_summary = None

        self.last_error = None

        self.last_execution_seconds = None

    @staticmethod
    def now():

        return datetime.now(
            timezone.utc
        ).isoformat()

    @staticmethod
    def read_boolean(name, default=False):

        value = os.getenv(
            name,
            str(default)
        ).strip().lower()

        if value not in ("true", "false"):

            raise ValueError(
                f"Invalid boolean setting: {name}"
            )

        return value == "true"

    def get_settings(self):

        interval = int(
            os.getenv(
                "NATIONAL_REFRESH_INTERVAL_MINUTES",
                "15"
            )
        )

        if not 5 <= interval <= 1440:

            raise ValueError(
                "National refresh interval must "
                "be between 5 and 1440 minutes."
            )

        return {

            "enabled": self.read_boolean(
                "NATIONAL_AUTO_REFRESH_ENABLED",
                False
            ),

            "run_on_startup": self.read_boolean(
                "NATIONAL_REFRESH_ON_STARTUP",
                False
            ),

            "allow_live_fetch": self.read_boolean(
                "NATIONAL_REFRESH_ALLOW_LIVE_FETCH",
                True
            ),

            "interval_minutes": interval,

            "timezone": "Asia/Kolkata"

        }

    def run_refresh_job(self):

        if not self.job_lock.acquire(
            blocking=False
        ):

            return {

                "status": "busy",

                "message": (
                    "National scheduler job "
                    "is already running."
                )

            }

        started = time.monotonic()

        self.last_started_at = self.now()

        self.last_error = None

        self.last_cycle_summary = None

        self.last_cycle_status = "running"

        print("\n" + "=" * 65)

        print(
            "DISASTERGUARD AI - "
            "AUTOMATIC NATIONAL REFRESH"
        )

        print("=" * 65)

        try:

            settings = self.get_settings()

            if not settings["enabled"]:

                self.last_cycle_status = "disabled"

                return {

                    "status": "disabled",

                    "message": (
                        "Automatic national refresh "
                        "is disabled."
                    )

                }

            result = self.refresh_service.refresh(

                allow_live_fetch=(
                    settings["allow_live_fetch"]
                ),

                force=True

            )

            self.last_cycle_status = result.get(
                "status",
                "unknown"
            )

            snapshot = result.get(
                "snapshot"
            ) or {}

            assessment = snapshot.get(
                "assessment"
            ) or {}

            summary = assessment.get(
                "summary"
            ) or {}

            self.last_cycle_summary = {

                "refresh_performed":
                    result.get(
                        "refresh_performed", False
                    ),

                "retrieval_status":
                    result.get(
                        "retrieval_status"
                    ),

                "snapshot_status":
                    snapshot.get(
                        "snapshot_status"
                    ),

                "snapshot_is_stale":
                    snapshot.get(
                        "is_stale"
                    ),

                "assessment_status":
                    assessment.get(
                        "status"
                    ),

                "assessment_generated_at":
                    assessment.get(
                        "generated_at"
                    ),

                "configured_districts":
                    summary.get(
                        "configured_districts"
                    ),

                "districts_with_weather":
                    summary.get(
                        "districts_with_weather"
                    ),

                "weather_coverage_percentage":
                    summary.get(
                        "weather_coverage_percentage"
                    ),

                "flood_associated_locations":
                    summary.get(
                        "flood_associated_locations"
                    ),

                "earthquakes_recorded":
                    summary.get(
                        "earthquakes_recorded"
                    ),

                "current_regional_cyclones":
                    summary.get(
                        "current_regional_cyclones"
                    ),

                "landslide_associated_locations":
                    summary.get(
                        "landslide_associated_locations"
                    ),

                "strong_wind_candidates":
                    summary.get(
                        "strong_wind_candidates"
                    )

            }

            if self.last_cycle_status == "failed":

                self.last_error = result.get(
                    "error",
                    "National refresh failed."
                )

            print(

                "[NATIONAL SCHEDULER] Status:",

                self.last_cycle_status

            )

            return result

        except Exception as error:

            self.last_cycle_status = "failed"

            self.last_error = str(error)

            print(

                "[NATIONAL SCHEDULER] Error:",

                error

            )

            return {

                "status": "failed",

                "error": str(error)

            }

        finally:

            self.last_completed_at = self.now()

            self.last_execution_seconds = round(

                time.monotonic() - started,

                2

            )

            self.job_lock.release()

    def start(self):

        with self.lifecycle_lock:

            settings = self.get_settings()

            if not settings["enabled"]:

                print(
                    "[NATIONAL SCHEDULER] "
                    "Automatic refresh disabled."
                )

                return False

            if (
                self.scheduler is not None
                and self.scheduler.running
            ):

                print(
                    "[NATIONAL SCHEDULER] "
                    "Already running."
                )

                return True

            scheduler = self.scheduler_factory(

                timezone=self.TIMEZONE

            )

            job_options = {

                "id": self.JOB_ID,

                "name":
                    "India National Disaster Monitoring",

                "minutes":
                    settings["interval_minutes"],

                "replace_existing": True,

                "max_instances": 1,

                "coalesce": True,

                "misfire_grace_time": 300

            }

            if settings["run_on_startup"]:

                job_options["next_run_time"] = (
                    datetime.now(self.TIMEZONE)
                )

            scheduler.add_job(

                self.run_refresh_job,

                trigger="interval",

                **job_options

            )

            self.scheduler = scheduler

            try:

                self.scheduler.start()

            except Exception:

                self.scheduler = None

                raise

            print(

                "[NATIONAL SCHEDULER] Started."

            )

            print(

                "[NATIONAL SCHEDULER] Interval:",

                settings["interval_minutes"],

                "minutes"

            )

            print(

                "[NATIONAL SCHEDULER] Live retrieval:",

                settings["allow_live_fetch"]

            )

            return True

    def stop(self):

        with self.lifecycle_lock:

            if self.scheduler is None:

                return False

            if self.scheduler.running:

                self.scheduler.shutdown(
                    wait=True
                )

            self.scheduler = None

            print(
                "[NATIONAL SCHEDULER] Stopped."
            )

            return True

    def get_status(self):

        settings = self.get_settings()

        running = bool(

            self.scheduler is not None

            and self.scheduler.running

        )

        next_run_at = None

        if running:

            job = self.scheduler.get_job(
                self.JOB_ID
            )

            if (
                job is not None
                and job.next_run_time is not None
            ):

                next_run_at = (
                    job.next_run_time.isoformat()
                )

        return {

            "enabled":
                settings["enabled"],

            "running":
                running,

            "interval_minutes":
                settings["interval_minutes"],

            "run_on_startup":
                settings["run_on_startup"],

            "allow_live_fetch":
                settings["allow_live_fetch"],

            "timezone":
                settings["timezone"],

            "job_id":
                self.JOB_ID,

            "job_in_progress":
                self.job_lock.locked(),

            "next_run_at":
                next_run_at,

            "last_started_at":
                self.last_started_at,

            "last_completed_at":
                self.last_completed_at,

            "last_cycle_status":
                self.last_cycle_status,

            "last_cycle_summary":
                self.last_cycle_summary,

            "last_execution_seconds":
                self.last_execution_seconds,

            "last_error":
                self.last_error

        }


national_scheduler = NationalScheduler()
