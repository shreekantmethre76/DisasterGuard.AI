
import os
import logging

from datetime import datetime, timezone
from threading import Lock

from apscheduler.schedulers.background import (
    BackgroundScheduler
)

from apscheduler.triggers.interval import (
    IntervalTrigger
)

from backend.database.notification_db import (
    notification_db
)

from backend.notifications.notification_service import (
    notification_service
)


logger = logging.getLogger(__name__)


class NotificationScheduler:

    JOB_ID = "disaster_monitoring_job"

    def __init__(
        self,
        service=notification_service,
        db=notification_db
    ):

        self.service = service

        self.db = db

        self.scheduler = None

        self.last_result = None

        self.last_started_at = None

        self.last_completed_at = None

        self.last_error = None

        self.state_lock = Lock()

        self.lifecycle_lock = Lock()

    @staticmethod
    def current_time():

        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def read_boolean(name, default="false"):

        return (
            os.getenv(name, default)
            .strip()
            .lower() == "true"
        )

    def get_settings(self):

        interval = int(

            os.getenv(
                "MONITORING_INTERVAL_MINUTES",
                "30"
            )

        )

        if not 1 <= interval <= 1440:

            raise ValueError(
                "Monitoring interval must be "
                "between 1 and 1440 minutes."
            )

        return {

            "enabled": self.read_boolean(
                "MONITORING_ENABLED"
            ),

            "interval_minutes": interval,

            "dry_run": self.read_boolean(
                "MONITORING_DRY_RUN",
                "true"
            ),

            "run_on_startup": self.read_boolean(
                "MONITORING_RUN_ON_STARTUP",
                "true"
            )

        }

    def run_monitoring_job(self):

        settings = self.get_settings()

        if not settings["enabled"]:

            return {

                "status": "skipped",

                "reason": "Monitoring disabled."

            }

        with self.state_lock:

            self.last_started_at = self.current_time()

            self.last_error = None

        logger.info(
            "Disaster monitoring cycle started."
        )

        try:

            result = self.service.run_monitoring_cycle(

                dry_run=settings["dry_run"]

            )

            with self.state_lock:

                self.last_result = result

                self.last_completed_at = (
                    self.current_time()
                )

            logger.info(

                "Monitoring cycle completed: %s",

                result.get("summary", result.get("status"))

            )

            return result

        except Exception as error:

            logger.exception(
                "Automatic monitoring cycle failed."
            )

            result = {

                "status": "failed",

                "error": str(error)

            }

            with self.state_lock:

                self.last_error = str(error)

                self.last_result = result

                self.last_completed_at = (
                    self.current_time()
                )

            return result

    def start(self):

        with self.lifecycle_lock:

            settings = self.get_settings()

            if not settings["enabled"]:

                return {

                    "status": "disabled",

                    "message": "Monitoring is disabled."

                }

            if self.scheduler and self.scheduler.running:

                return {

                    "status": "already_running",

                    "message": "Scheduler already running."

                }

            self.db.initialize_database()

            self.scheduler = BackgroundScheduler(

                timezone="Asia/Kolkata",

                job_defaults={

                    "coalesce": True,

                    "max_instances": 1,

                    "misfire_grace_time": 300

                }

            )

            trigger = IntervalTrigger(

                minutes=settings["interval_minutes"],

                timezone="Asia/Kolkata"

            )

            job_options = {}

            if settings["run_on_startup"]:

                job_options["next_run_time"] = (
                    datetime.now(timezone.utc)
                )

            self.scheduler.add_job(

                func=self.run_monitoring_job,

                trigger=trigger,

                id=self.JOB_ID,

                name="DisasterGuard AI Monitoring",

                replace_existing=True,

                **job_options

            )

            self.scheduler.start()

            logger.info(

                "Monitoring scheduler started. "
                "Interval: %s minutes. Dry run: %s",

                settings["interval_minutes"],

                settings["dry_run"]

            )

            return {

                "status": "started",

                "interval_minutes":
                    settings["interval_minutes"],

                "dry_run": settings["dry_run"]

            }

    def stop(self):

        with self.lifecycle_lock:

            if not self.scheduler:

                return {

                    "status": "not_running"

                }

            if self.scheduler.running:

                self.scheduler.shutdown(wait=True)

            self.scheduler = None

            logger.info(
                "Monitoring scheduler stopped."
            )

            return {

                "status": "stopped"

            }

    def get_status(self):

        settings = self.get_settings()

        running = bool(

            self.scheduler
            and self.scheduler.running

        )

        next_run_at = None

        if running:

            job = self.scheduler.get_job(

                self.JOB_ID

            )

            if job and job.next_run_time:

                next_run_at = (
                    job.next_run_time.isoformat()
                )

        with self.state_lock:

            last_result = self.last_result or {}

            return {

                "enabled": settings["enabled"],

                "running": running,

                "interval_minutes":
                    settings["interval_minutes"],

                "dry_run": settings["dry_run"],

                "run_on_startup":
                    settings["run_on_startup"],

                "next_run_at": next_run_at,

                "last_started_at":
                    self.last_started_at,

                "last_completed_at":
                    self.last_completed_at,

                "last_cycle_status":
                    last_result.get("status"),

                "last_cycle_summary":
                    last_result.get("summary"),

                "last_error": self.last_error,

                "automatic_email_enabled":
                    self.service.delivery_enabled(),

                "custom_sms_available": False

            }


notification_scheduler = NotificationScheduler()
