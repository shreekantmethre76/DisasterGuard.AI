
import os
import math
import time
import json

from datetime import datetime, timezone
from threading import Lock

from dotenv import load_dotenv

from backend.services.national.national_cache import (
    national_cache
)

from backend.services.national.national_assessment_service import (
    national_assessment_service
)

from backend.services.national.location_service import (
    district_location_service
)


load_dotenv()


class NationalRefreshService:

    def __init__(
        self,
        assessment_service=None,
        cache=None,
        location_service=None
    ):

        self.assessment_service = (
            assessment_service
            or national_assessment_service
        )

        self.cache = cache or national_cache

        self.location_service = (
            location_service
            or district_location_service
        )

        self.forecast_days = int(
            os.getenv(
                "NATIONAL_FORECAST_DAYS",
                "7"
            )
        )

        self.cache_minutes = float(
            os.getenv(
                "NATIONAL_SNAPSHOT_CACHE_MINUTES",
                "15"
            )
        )

        if not 1 <= self.forecast_days <= 7:

            raise ValueError(
                "Invalid national forecast duration."
            )

        if (
            not math.isfinite(self.cache_minutes)
            or self.cache_minutes < 5
        ):

            raise ValueError(
                "Snapshot cache duration must be "
                "at least 5 minutes."
            )

        self.lock = Lock()

        self.last_started_at = None

        self.last_completed_at = None

        self.last_refresh_status = None

        self.last_error = None

    @staticmethod
    def now():

        return datetime.now(
            timezone.utc
        ).isoformat()

    def get_cache_key(self):

        return (
            "national_assessment_snapshot_v1:"
            f"{self.forecast_days}"
        )

    def get_monitoring_points(self):

        locations = (
            self.location_service.get_all_locations()
        )

        points = []

        for location in locations:

            points.append({

                "location_id":
                    location["location_id"],

                "location_name":
                    location["location_name"],

                "state":
                    location["state"],

                "latitude":
                    float(location["latitude"]),

                "longitude":
                    float(location["longitude"]),

                "monitor_flood":
                    bool(location["monitor_flood"]),

                "monitor_landslide":
                    bool(location["monitor_landslide"]),

                "monitor_cyclone":
                    bool(location["monitor_cyclone"])

            })

        states = sorted({

            point["state"]

            for point in points

        })

        return {

            "country": "India",

            "configured_monitoring_points":
                len(points),

            "configured_states_and_territories":
                len(states),

            "states":
                states,

            "monitoring_points":
                points,

            "coverage_type":
                "District representative points",

            "nationwide_complete_coverage":
                False

        }

    def get_snapshot(
        self,
        allow_stale=True
    ):

        cached = self.cache.get(

            self.get_cache_key(),

            allow_stale=allow_stale

        )

        if cached is None:

            return {

                "status": "unavailable",

                "snapshot_available": False,

                "snapshot_status": "missing",

                "assessment": None,

                "cached_at": None,

                "expires_at": None,

                "age_minutes": None,

                "is_stale": None,

                "refresh_in_progress":
                    self.lock.locked(),

                "message": (
                    "No saved national assessment "
                    "is available. A refresh is required."
                )

            }

        is_stale = bool(
            cached["is_expired"]
        )

        return {

            "status": "success",

            "snapshot_available": True,

            "snapshot_status": (
                "stale" if is_stale else "fresh"
            ),

            "assessment":
                cached["data"],

            "cached_at":
                cached["cached_at"],

            "expires_at":
                cached["expires_at"],

            "age_minutes":
                round(
                    cached["age_hours"] * 60,
                    2
                ),

            "is_stale":
                is_stale,

            "refresh_in_progress":
                self.lock.locked(),

            "message": (

                "Saved assessment is outdated. "
                "Refresh required."

                if is_stale

                else

                "Saved national assessment available."

            )

        }

    def refresh(
        self,
        allow_live_fetch=False,
        force=False
    ):

        if type(allow_live_fetch) is not bool:

            raise ValueError(
                "allow_live_fetch must be boolean."
            )

        if type(force) is not bool:

            raise ValueError(
                "force must be boolean."
            )

        if not self.lock.acquire(blocking=False):

            return {

                "status": "busy",

                "refresh_performed": False,

                "message": (
                    "National refresh is already running."
                ),

                "snapshot":
                    self.get_snapshot(
                        allow_stale=True
                    )

            }

        try:

            return self.run_refresh(

                allow_live_fetch,

                force

            )

        finally:

            self.lock.release()

    def run_refresh(
        self,
        allow_live_fetch,
        force
    ):

        existing = self.get_snapshot(
            allow_stale=False
        )

        # Reuse a fresh snapshot unless explicitly
        # requesting a new assessment.

        if (
            existing["snapshot_available"]
            and not force
        ):

            existing["refresh_in_progress"] = False

            return {

                "status": "success",

                "refresh_performed": False,

                "retrieval_status": "cached",

                "snapshot": existing

            }

        started = time.monotonic()

        self.last_started_at = self.now()

        self.last_error = None

        print("=" * 65)

        print(
            "DISASTERGUARD AI - NATIONAL REFRESH"
        )

        print("=" * 65)

        try:

            result = (
                self.assessment_service.assess_india(

                    forecast_days=self.forecast_days,

                    allow_live_fetch=allow_live_fetch

                )
            )

            assessment_status = result.get(
                "status"
            )

            self.last_refresh_status = (
                assessment_status
            )

            if assessment_status not in (

                "success",

                "partial"

            ):

                raise RuntimeError(

                    "No usable national assessment. "

                    f"Status: {assessment_status}"

                )

            # Verify the response before persistence.

            json.dumps(
                result,
                allow_nan=False
            )

            self.cache.set(

                self.get_cache_key(),

                result,

                ttl_hours=(
                    self.cache_minutes / 60
                )

            )

            self.last_completed_at = self.now()

            snapshot = self.get_snapshot(
                allow_stale=False
            )

            snapshot["refresh_in_progress"] = False

            return {

                "status": assessment_status,

                "refresh_performed": True,

                "retrieval_status":
                    "new_assessment",

                "live_fetch_allowed":
                    allow_live_fetch,

                "snapshot":
                    snapshot,

                "execution_time_seconds":
                    round(
                        time.monotonic() - started,
                        2
                    )

            }

        except Exception as error:

            self.last_refresh_status = "failed"

            self.last_error = str(error)

            self.last_completed_at = self.now()

            print(

                "[NATIONAL REFRESH] Failed:",

                error

            )

            # Preserve the previous snapshot when
            # a new assessment cannot be generated.

            previous = self.get_snapshot(
                allow_stale=True
            )

            previous["refresh_in_progress"] = False

            return {

                "status": "failed",

                "refresh_performed": True,

                "retrieval_status": (
                    "previous_snapshot"
                    if previous["snapshot_available"]
                    else "unavailable"
                ),

                "error":
                    str(error),

                "snapshot":
                    previous,

                "execution_time_seconds":
                    round(
                        time.monotonic() - started,
                        2
                    )

            }

    def get_status(self):

        snapshot = self.get_snapshot(
            allow_stale=True
        )

        assessment = (
            snapshot.get("assessment") or {}
        )

        summary = (
            assessment.get("summary") or {}
        )

        return {

            "forecast_days":
                self.forecast_days,

            "snapshot_cache_minutes":
                self.cache_minutes,

            "refresh_in_progress":
                self.lock.locked(),

            "snapshot_available":
                snapshot["snapshot_available"],

            "snapshot_status":
                snapshot["snapshot_status"],

            "snapshot_age_minutes":
                snapshot["age_minutes"],

            "snapshot_cached_at":
                snapshot["cached_at"],

            "snapshot_expires_at":
                snapshot["expires_at"],

            "last_started_at":
                self.last_started_at,

            "last_completed_at":
                self.last_completed_at,

            "last_refresh_status":
                self.last_refresh_status,

            "last_error":
                self.last_error,

            "assessment_status":
                assessment.get("status"),

            "districts_with_weather":
                summary.get(
                    "districts_with_weather"
                ),

            "weather_coverage_percentage":
                summary.get(
                    "weather_coverage_percentage"
                ),

            "persistent_storage":
                True,

            "cache_status":
                self.cache.get_status()

        }


national_refresh_service = NationalRefreshService()
