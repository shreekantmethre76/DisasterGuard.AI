
import os
import logging

from datetime import datetime, timezone
from threading import Lock

from backend.database.notification_db import notification_db

from backend.services.disaster_assessment_service import (
    disaster_assessment_service
)

from backend.notifications.alert_rules import alert_rules

from backend.notifications.email_service import email_service


logger = logging.getLogger(__name__)


class NotificationService:

    def __init__(
        self,
        db=notification_db,
        assessment_service=disaster_assessment_service,
        rules=alert_rules,
        email_sender=email_service
    ):

        self.db = db

        self.assessment_service = assessment_service

        self.rules = rules

        self.email_sender = email_sender

        self.monitoring_lock = Lock()

    @staticmethod
    def current_time():

        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def delivery_enabled():

        return (
            os.getenv(
                "AUTO_NOTIFICATION_ENABLED",
                "false"
            ).lower() == "true"
        )

    @staticmethod
    def recipient_allowed(email):

        # Local project protection:
        # Only explicitly approved recipients are allowed.

        approved = {

            item.strip().lower()

            for item in os.getenv(
                "APPROVED_NOTIFICATION_EMAILS",
                ""
            ).split(",")

            if item.strip()

        }

        return bool(
            email and email.lower() in approved
        )

    def get_coverage_warnings(
        self,
        disaster_type,
        result,
        forecast_days
    ):

        assessment = result.get("assessment", {})

        summary = assessment.get("summary", {})

        warnings = []

        if disaster_type in {"flood", "landslide"}:

            predictions = assessment.get(
                "daily_predictions", []
            )

            if len(predictions) < forecast_days:

                warnings.append(
                    "Incomplete forecast coverage."
                )

        elif disaster_type == "earthquake":

            if summary.get("event_limit_reached"):

                warnings.append(
                    "Earthquake event limit reached."
                )

            if summary.get("events_skipped", 0) > 0:

                warnings.append(
                    "Some earthquake records were skipped."
                )

        elif disaster_type == "cyclone":

            if summary.get("gdacs_available") is not True:

                warnings.append(
                    "GDACS provider unavailable."
                )

            elif summary.get("geometry_complete") is False:

                warnings.append(
                    "Cyclone geometry retrieval incomplete."
                )

            records = assessment.get(
                "track_analysis", []
            )

            count = summary.get(
                "current_cyclones_within_radius"
            )

            if isinstance(count, int) and len(records) < count:

                warnings.append(
                    "Some cyclone records are missing."
                )

            for record in records:

                skipped = record.get(
                    "summary", {}
                ).get("geometry_records_skipped", 0)

                if (
                    record.get("status") == "partial_analysis"
                    or skipped > 0
                ):

                    warnings.append(
                        "Incomplete cyclone geometry analysis."
                    )

        return list(dict.fromkeys(warnings))

    def deliver_alert(
        self,
        subscriber,
        alert,
        dry_run=True
    ):

        subscriber_id = subscriber["id"]

        # Refresh subscriber preferences before delivery.

        current = self.db.get_subscriber(subscriber_id)

        if not current or not current["active"]:

            return {
                "status": "skipped",
                "reason": "Subscriber inactive."
            }

        if alert["disaster_type"] not in current["disaster_types"]:

            return {
                "status": "skipped",
                "reason": "Disaster type not subscribed."
            }

        if not current["email_enabled"]:

            return {
                "status": "skipped",
                "reason": "Email channel disabled."
            }

        if self.db.notification_exists(
            subscriber_id,
            alert["alert_key"],
            "email"
        ):

            return {
                "status": "duplicate",
                "alert_key": alert["alert_key"]
            }

        if dry_run:

            return {

                "status": "preview",

                "alert_key": alert["alert_key"],

                "subject": alert["subject"],

                "message": alert["message"]

            }

        if not self.delivery_enabled():

            return {
                "status": "skipped",
                "reason": "Automatic delivery disabled."
            }

        if not self.recipient_allowed(current["email"]):

            return {
                "status": "skipped",
                "reason": "Recipient not approved."
            }

        # Reserve the notification before sending.
        # The database UNIQUE constraint prevents duplicates.

        notification_id = self.db.create_notification(

            subscriber_id=subscriber_id,

            disaster_type=alert["disaster_type"],

            alert_key=alert["alert_key"],

            channel="email",

            subject=alert["subject"],

            message=alert["message"]

        )

        if notification_id is None:

            return {
                "status": "skipped",
                "reason": "Duplicate or inactive subscription."
            }

        try:

            result = self.email_sender.send_email(

                recipient=current["email"],

                subject=alert["subject"],

                message=alert["message"]

            )

            if result.get("success"):

                # SMTP acceptance does not prove inbox delivery.

                self.db.update_notification_status(

                    notification_id=notification_id,

                    status="submitted"

                )

                return {

                    "status": "submitted",

                    "notification_id": notification_id

                }

            self.db.update_notification_status(

                notification_id=notification_id,

                status="failed",

                error_message=str(
                    result.get("message")
                    or result.get("error")
                    or "Email submission failed."
                )[:500]

            )

            return {

                "status": "failed",

                "notification_id": notification_id

            }

        except Exception:

            logger.exception(
                "Notification delivery error."
            )

            self.db.update_notification_status(

                notification_id=notification_id,

                status="failed",

                error_message=(
                    "Unexpected delivery error. "
                    "Delivery outcome may be uncertain."
                )

            )

            return {

                "status": "failed",

                "notification_id": notification_id

            }

    def monitor_subscriber(
        self,
        subscriber,
        dry_run=True
    ):

        result = {

            "subscriber_id": subscriber["id"],

            "location_name": subscriber["location_name"],

            "dry_run": dry_run,

            "assessments": [],

            "notifications": [],

            "errors": [],

            "warnings": []

        }

        if subscriber.get("sms_enabled"):

            result["warnings"].append(
                "Custom SMS delivery is unavailable "
                "on the current Twilio trial."
            )

        for disaster_type in subscriber["disaster_types"]:

            try:

                assessment = (
                    self.assessment_service.assess_disaster(

                        disaster_type=disaster_type,

                        latitude=subscriber["latitude"],

                        longitude=subscriber["longitude"],

                        location_name=subscriber["location_name"],

                        forecast_days=subscriber["forecast_days"]

                    )
                )

                warnings = self.get_coverage_warnings(

                    disaster_type,

                    assessment,

                    subscriber["forecast_days"]

                )

                alerts = self.rules.evaluate(assessment)

                result["assessments"].append({

                    "disaster_type": disaster_type,

                    "status": (
                        "partial" if warnings else "success"
                    ),

                    "alerts_generated": len(alerts),

                    "coverage_warnings": warnings

                })

                for alert in alerts:

                    delivery = self.deliver_alert(

                        subscriber=subscriber,

                        alert=alert,

                        dry_run=dry_run

                    )

                    result["notifications"].append({

                        "disaster_type": disaster_type,

                        "alert_key": alert["alert_key"],

                        **delivery

                    })

            except Exception as error:

                logger.exception(
                    "Disaster monitoring failed: %s",
                    disaster_type
                )

                result["errors"].append({

                    "disaster_type": disaster_type,

                    "error": str(error)

                })

        result["status"] = (

            "partial"

            if (
                result["errors"]
                or result["warnings"]
                or any(
                    item["status"] == "partial"
                    for item in result["assessments"]
                )
                or any(
                    item["status"] == "failed"
                    for item in result["notifications"]
                )
            )

            else "completed"

        )

        return result

    def run_monitoring_cycle(self, dry_run=True):

        if not self.monitoring_lock.acquire(
            blocking=False
        ):

            return {

                "status": "skipped",

                "reason": "Monitoring already running."

            }

        try:

            started_at = self.current_time()

            subscribers = self.db.get_active_subscribers()

            results = []

            for subscriber in subscribers:

                result = self.monitor_subscriber(

                    subscriber=subscriber,

                    dry_run=dry_run

                )

                results.append(result)

            notifications = [

                item

                for result in results

                for item in result["notifications"]

            ]

            summary = {

                "subscribers_monitored": len(subscribers),

                "assessments_completed": sum(

                    len(result["assessments"])

                    for result in results

                ),

                "alerts_generated": sum(

                    item["alerts_generated"]

                    for result in results

                    for item in result["assessments"]

                ),

                "notifications_previewed": sum(

                    item["status"] == "preview"

                    for item in notifications

                ),

                "emails_submitted": sum(

                    item["status"] == "submitted"

                    for item in notifications

                ),

                "duplicates_prevented": sum(

                    item["status"] == "duplicate"

                    for item in notifications

                ),

                "notifications_failed": sum(

                    item["status"] == "failed"

                    for item in notifications

                ),

                "notifications_skipped": sum(

                    item["status"] == "skipped"

                    for item in notifications

                ),

                "assessment_errors": sum(

                    len(result["errors"])

                    for result in results

                )

            }

            return {

                "status": (

                    "partial"

                    if any(
                        result["status"] == "partial"
                        for result in results
                    )

                    else "completed"

                ),

                "dry_run": dry_run,

                "started_at": started_at,

                "completed_at": self.current_time(),

                "summary": summary,

                "results": results

            }

        finally:

            self.monitoring_lock.release()


notification_service = NotificationService()
