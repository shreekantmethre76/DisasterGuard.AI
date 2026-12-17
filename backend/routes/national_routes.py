
import logging

from typing import Optional

from fastapi import (
    APIRouter,
    HTTPException,
    Query,
    Request
)

from pydantic import (
    BaseModel,
    ConfigDict,
    StrictBool
)

from backend.services.national.national_refresh_service import (
    national_refresh_service
)

from backend.services.national.national_ai_service import (
    national_ai_service
)


logger = logging.getLogger(__name__)


router = APIRouter(

    prefix="/api/national",

    tags=["India Live Disaster Monitor"]

)


# --------------------------------------------------
# Request schemas
# --------------------------------------------------

class NationalRefreshRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    allow_live_fetch: StrictBool = False

    force: StrictBool = False


class NationalAIRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    force: StrictBool = False


# --------------------------------------------------
# Local operation protection
# --------------------------------------------------

def require_local_request(request: Request):

    if (

        request.client is None

        or request.client.host not in (
            "127.0.0.1",
            "::1"
        )

    ):

        raise HTTPException(

            status_code=403,

            detail=(
                "This operation is restricted "
                "to the local application."
            )

        )

    # Reject browser requests originating
    # from unrelated websites.

    origin = request.headers.get("origin")

    if origin is not None:

        allowed_origins = {

            "http://127.0.0.1:8000",

            "http://localhost:8000"

        }

        if origin not in allowed_origins:

            raise HTTPException(

                status_code=403,

                detail="Invalid request origin."

            )


# --------------------------------------------------
# Configured monitoring locations
# --------------------------------------------------

@router.get("/locations")
def get_monitoring_locations(

    state: Optional[str] = Query(
        default=None,
        max_length=100
    ),

    search: Optional[str] = Query(
        default=None,
        max_length=100
    )

):

    try:

        result = (
            national_refresh_service
            .get_monitoring_points()
        )

        points = result["monitoring_points"]

        if state:

            state_name = (
                state.strip().casefold()
            )

            points = [

                point

                for point in points

                if point["state"].casefold()
                == state_name

            ]

        if search:

            query = search.strip().casefold()

            points = [

                point

                for point in points

                if (

                    query in point[
                        "location_name"
                    ].casefold()

                    or query in point[
                        "state"
                    ].casefold()

                    or query in point[
                        "location_id"
                    ].casefold()

                )

            ]

        return {

            "status": "success",

            "country": "India",

            "configured_monitoring_points":

                result[
                    "configured_monitoring_points"
                ],

            "configured_states_and_territories":

                result[
                    "configured_states_and_territories"
                ],

            "returned_points":
                len(points),

            "state_filter":
                state,

            "search_query":
                search,

            "states":
                result["states"],

            "monitoring_points":
                points,

            "coverage_type":
                result["coverage_type"],

            "nationwide_complete_coverage":
                False

        }

    except Exception:

        logger.exception(
            "Unable to retrieve monitoring locations."
        )

        raise HTTPException(

            status_code=503,

            detail=(
                "Monitoring locations are unavailable."
            )

        )


# --------------------------------------------------
# Latest national assessment
# --------------------------------------------------

@router.get("/assessment")
def get_national_assessment(

    include_details: bool = False

):

    try:

        snapshot = (
            national_refresh_service.get_snapshot(
                allow_stale=True
            )
        )

        assessment = snapshot.get(
            "assessment"
        )

        if not assessment:

            return {

                "status": "unavailable",

                "snapshot_available": False,

                "snapshot_status": "missing",

                "assessment": None,

                "message": (
                    "No national assessment has been "
                    "generated. Refresh the monitor first."
                )

            }

        if include_details:

            response_assessment = assessment

        else:

            services = (
                assessment.get("services") or {}
            )

            service_details = {}

            for name, service in services.items():

                service_details[name] = {

                    "status":
                        service.get("status"),

                    "summary":
                        service.get("summary"),

                    "fetched_at":
                        service.get("fetched_at"),

                    "weather_fetched_at":
                        service.get("weather_fetched_at"),

                    "generated_at":
                        service.get("generated_at"),

                    "data_sources":
                        service.get("data_sources"),

                    "disclaimer":
                        service.get("disclaimer")

                }

            response_assessment = {

                "status":
                    assessment.get("status"),

                "country":
                    assessment.get("country"),

                "generated_at":
                    assessment.get("generated_at"),

                "forecast_days":
                    assessment.get("forecast_days"),

                "summary":
                    assessment.get("summary"),

                "service_status":
                    assessment.get("service_status"),

                "completed_services":
                    assessment.get("completed_services"),

                "incomplete_services":
                    assessment.get("incomplete_services"),

                "services":
                    service_details,

                "map_point_count":
                    assessment.get("map_point_count"),

                "data_sources":
                    assessment.get("data_sources"),

                "execution_time_seconds":
                    assessment.get("execution_time_seconds"),

                "disclaimer":
                    assessment.get("disclaimer")

            }

        return {

            "status": assessment.get("status"),

            "snapshot_available": True,

            "snapshot_status":
                snapshot["snapshot_status"],

            "cached_at":
                snapshot["cached_at"],

            "expires_at":
                snapshot["expires_at"],

            "age_minutes":
                snapshot["age_minutes"],

            "is_stale":
                snapshot["is_stale"],

            "refresh_in_progress":
                snapshot["refresh_in_progress"],

            "assessment":
                response_assessment,

            "forecast_accuracy_validated":
                False,

            "nationwide_complete_coverage":
                False,

            "experimental":
                True

        }

    except Exception:

        logger.exception(
            "Unable to retrieve national assessment."
        )

        raise HTTPException(

            status_code=503,

            detail=(
                "National assessment is unavailable."
            )

        )


# --------------------------------------------------
# National map data
# --------------------------------------------------

@router.get("/map")
def get_national_map(

    include_monitoring_points: bool = True,

    state: Optional[str] = Query(
        default=None,
        max_length=100
    )

):

    try:

        configuration = (
            national_refresh_service
            .get_monitoring_points()
        )

        snapshot = (
            national_refresh_service.get_snapshot(
                allow_stale=True
            )
        )

        assessment = (
            snapshot.get("assessment") or {}
        )

        services = (
            assessment.get("services") or {}
        )

        weather_service = (
            services.get("weather") or {}
        )

        weather_result = (
            weather_service.get("weather") or {}
        )

        weather_locations = {

            item["location_id"]: item

            for item in weather_result.get(
                "locations", []
            )

        }

        monitoring_points = []

        for point in configuration[
            "monitoring_points"
        ]:

            if state and (

                point["state"].casefold()

                != state.strip().casefold()

            ):

                continue

            weather = weather_locations.get(
                point["location_id"]
            )

            record = dict(point)

            record["category"] = (
                "monitoring_point"
            )

            record["weather_available"] = (
                weather is not None
            )

            record["weather_freshness"] = (
                "not_verified"
                if weather is not None
                else "unavailable"
            )

            record["weather_summary"] = (

                weather.get("summary")

                if weather is not None

                else None

            )

            record["current_weather"] = (

                weather.get("current_weather")

                if weather is not None

                else None

            )

            record["weather_fetched_at"] = (

                weather.get("weather_fetched_at")

                if weather is not None

                else None

            )

            monitoring_points.append(record)

        disaster_points = list(

            assessment.get("map_points", [])

        )

        # Only filter markers that have an
        # explicit state field.
        # Earthquakes and cyclone centroids may
        # be outside Indian administrative boundaries.

        if state:

            disaster_points = [

                point

                for point in disaster_points

                if (

                    not point.get("state")

                    or str(point["state"]).casefold()
                    == state.strip().casefold()

                )

            ]

        return {

            "status": (
                assessment.get("status")
                if assessment
                else "unavailable"
            ),

            "country": "India",

            "map_center": {

                "latitude": 22.5,

                "longitude": 79.0

            },

            "default_zoom": 5,

            "configured_monitoring_points":

                configuration[
                    "configured_monitoring_points"
                ],

            "returned_monitoring_points": (

                len(monitoring_points)

                if include_monitoring_points

                else 0

            ),

            "monitoring_points": (

                monitoring_points

                if include_monitoring_points

                else []

            ),

            "disaster_points":
                disaster_points,

            "disaster_point_count":
                len(disaster_points),

            "snapshot_available":
                snapshot["snapshot_available"],

            "snapshot_status":
                snapshot["snapshot_status"],

            "snapshot_is_stale":
                snapshot["is_stale"],

            "snapshot_cached_at":
                snapshot["cached_at"],

            "state_filter":
                state,

            "state_filter_note": (
                "Regional markers without state "
                "assignments remain visible."
            ),

            "nationwide_complete_coverage":
                False,

            "experimental":
                True

        }

    except Exception:

        logger.exception(
            "Unable to retrieve national map data."
        )

        raise HTTPException(

            status_code=503,

            detail="National map data is unavailable."

        )


# --------------------------------------------------
# State-wise monitoring information
# --------------------------------------------------

@router.get("/states")
def get_national_states():

    try:

        configuration = (
            national_refresh_service
            .get_monitoring_points()
        )

        snapshot = (
            national_refresh_service.get_snapshot(
                allow_stale=True
            )
        )

        assessment = (
            snapshot.get("assessment") or {}
        )

        services = (
            assessment.get("services") or {}
        )

        weather_service = (
            services.get("weather") or {}
        )

        weather_result = (
            weather_service.get("weather") or {}
        )

        states = {}

        for point in configuration[
            "monitoring_points"
        ]:

            name = point["state"]

            if name not in states:

                states[name] = {

                    "state": name,

                    "configured_monitoring_points": 0,

                    "points_with_weather": (

                        0 if assessment else None

                    ),

                    "weather_coverage_percentage":
                        None

                }

            states[name][
                "configured_monitoring_points"
            ] += 1

        for location in weather_result.get(
            "locations", []
        ):

            name = location.get("state")

            if name in states:

                states[name][
                    "points_with_weather"
                ] += 1

        for record in states.values():

            available = record[
                "points_with_weather"
            ]

            configured = record[
                "configured_monitoring_points"
            ]

            if available is not None:

                record[
                    "weather_coverage_percentage"
                ] = round(

                    available / configured * 100,

                    2

                )

        return {

            "status": "success",

            "country": "India",

            "total_states_and_territories":
                len(states),

            "configured_monitoring_points":

                configuration[
                    "configured_monitoring_points"
                ],

            "snapshot_available":
                snapshot["snapshot_available"],

            "snapshot_status":
                snapshot["snapshot_status"],

            "snapshot_cached_at":
                snapshot["cached_at"],

            "states": sorted(

                states.values(),

                key=lambda item: item["state"]

            ),

            "coverage_note": (

                "Weather counts describe the saved "

                "assessment, not independently verified "

                "current provider freshness."

            )

        }

    except Exception:

        logger.exception(
            "Unable to retrieve state information."
        )

        raise HTTPException(

            status_code=503,

            detail=(
                "State monitoring information "
                "is unavailable."
            )

        )


# --------------------------------------------------
# Manual national refresh
# --------------------------------------------------

@router.post("/refresh")
def refresh_national_assessment(

    payload: NationalRefreshRequest,

    request: Request

):

    require_local_request(request)

    try:

        result = national_refresh_service.refresh(

            allow_live_fetch=payload.allow_live_fetch,

            force=payload.force

        )

        snapshot = (
            result.get("snapshot") or {}
        )

        assessment = (
            snapshot.get("assessment") or {}
        )

        return {

            "status":
                result.get("status"),

            "refresh_performed":
                result.get("refresh_performed"),

            "retrieval_status":
                result.get("retrieval_status"),

            "snapshot_available":
                snapshot.get("snapshot_available"),

            "snapshot_status":
                snapshot.get("snapshot_status"),

            "snapshot_is_stale":
                snapshot.get("is_stale"),

            "cached_at":
                snapshot.get("cached_at"),

            "assessment_status":
                assessment.get("status"),

            "summary":
                assessment.get("summary"),

            "service_status":
                assessment.get("service_status"),

            "execution_time_seconds":
                result.get("execution_time_seconds"),

            "message": (

                "National refresh failed. "

                "Previous saved information may remain available."

                if result.get("status") == "failed"

                else result.get("message")

            )

        }

    except Exception:

        logger.exception(
            "National refresh operation failed."
        )

        raise HTTPException(

            status_code=503,

            detail="National refresh failed."

        )


# --------------------------------------------------
# Gemini national AI summary
# --------------------------------------------------

@router.post("/ai-summary")
def generate_national_ai_summary(

    payload: NationalAIRequest,

    request: Request

):

    require_local_request(request)

    try:

        return national_ai_service.generate_summary(

            force=payload.force

        )

    except Exception:

        logger.exception(
            "National AI summary operation failed."
        )

        raise HTTPException(

            status_code=503,

            detail=(
                "National AI summary is unavailable."
            )

        )
