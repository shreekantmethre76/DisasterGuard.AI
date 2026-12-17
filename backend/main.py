# Import RAG first to configure native thread settings.

import backend.rag

import logging

from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI
from backend.security.middleware import SecurityMiddleware

from fastapi.responses import (
    JSONResponse,
    FileResponse
)
from backend.database.auth_db import auth_db

from backend.routes.auth_routes import (
    router as auth_router
)

from fastapi.staticfiles import StaticFiles

from backend.utils.config import (
    APP_NAME,
    APP_VERSION,
    DISASTER_TYPES
)

from backend.services.model_loader import model_loader

from backend.database.notification_db import notification_db

from backend.notifications.notification_scheduler import (
    notification_scheduler
)

from backend.services.national.national_scheduler import (
    national_scheduler
)

from backend.services.national.national_refresh_service import (
    national_refresh_service
)

from backend.routes import (
    model_routes,
    weather_routes,
    prediction_routes,
    rag_routes,
    intelligent_routes,
    national_routes,
    notification_routes
)


# --------------------------------------------------
# Logging configuration
# --------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


# --------------------------------------------------
# Frontend configuration
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parents[1]

FRONTEND_DIR = BASE_DIR / "frontend"


# --------------------------------------------------
# Safe scheduler status
# --------------------------------------------------

def get_safe_scheduler_status(scheduler):

    try:

        status = dict(
            scheduler.get_status()
        )

        last_error = status.pop(
            "last_error",
            None
        )

        status["last_cycle_error"] = bool(
            last_error
        )

        status["status_available"] = True

        return status

    except Exception:

        logger.exception(
            "Unable to retrieve scheduler status."
        )

        return {

            "enabled": None,

            "running": False,

            "status_available": False,

            "last_cycle_error": True

        }


def scheduler_is_healthy(status):

    if not status.get(
        "status_available", False
    ):

        return False

    return (

        status.get("enabled") is False

        or status.get("running") is True

    )


# --------------------------------------------------
# Application lifespan
# --------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):

    print("\n" + "=" * 65)

    print("DISASTERGUARD AI - BACKEND STARTUP")

    print("=" * 65)

    # Step 1: Load all trained ML models.

    model_loader.load_all_models()

    loaded_models = len(model_loader.models)

    if loaded_models != len(DISASTER_TYPES):

        raise RuntimeError(
            "Not all disaster models were loaded."
        )

    print(

        f"\nML models loaded: "

        f"{loaded_models}/{len(DISASTER_TYPES)}"

    )

    try:

        # Step 2: Initialize notification database.

        try:

            notification_db.initialize_database()
            auth_db.initialize_database()

            print("Authentication database initialized.")

            print(
                "\nNotification database initialized."
            )

            database_status = (
                notification_db.get_database_status()
            )

            print(

                "Active subscribers:",

                database_status["active_subscribers"]

            )

            # Step 3: Start notification scheduler.

            scheduler_result = (
                notification_scheduler.start()
            )

            print("\nNotification Scheduler:")

            if isinstance(
                scheduler_result, dict
            ):

                for key, value in (
                    scheduler_result.items()
                ):

                    print(f"{key}: {value}")

            else:

                print(
                    "Startup result:",
                    scheduler_result
                )

        except Exception:

            logger.exception(
                "Notification scheduler startup failed."
            )

        # Step 4: Load configured national monitoring points.

        try:

            monitoring_points = (
                national_refresh_service
                .get_monitoring_points()
            )

            print("\nNational Monitoring Configuration:")

            print(

                "Configured monitoring points:",

                monitoring_points[
                    "configured_monitoring_points"
                ]

            )

            print(

                "States and union territories:",

                monitoring_points[
                    "configured_states_and_territories"
                ]

            )

        except Exception:

            logger.exception(
                "National monitoring dataset unavailable."
            )

        # Step 5: Check existing national snapshot.

        try:

            snapshot = (
                national_refresh_service.get_snapshot(
                    allow_stale=True
                )
            )

            print("\nNational Snapshot:")

            print(

                "Available:",

                snapshot["snapshot_available"]

            )

            print(

                "Status:",

                snapshot["snapshot_status"]

            )

            print(

                "Cached at:",

                snapshot["cached_at"]

            )

        except Exception:

            logger.exception(
                "National snapshot unavailable."
            )

        # Step 6: Start national monitoring scheduler.

        try:

            national_scheduler.start()

            national_status = (
                get_safe_scheduler_status(
                    national_scheduler
                )
            )

            print("\nNational Monitoring Scheduler:")

            print(

                "Enabled:",

                national_status.get("enabled")

            )

            print(

                "Running:",

                national_status.get("running")

            )

            print(

                "Interval:",

                national_status.get(
                    "interval_minutes"
                ),

                "minutes"

            )

            print(

                "Next refresh:",

                national_status.get(
                    "next_run_at"
                )

            )

        except Exception:

            logger.exception(
                "National scheduler startup failed."
            )

        print("\n" + "=" * 65)

        print("DISASTERGUARD AI BACKEND READY")

        print("=" * 65)

        yield

    finally:

        # Gracefully stop both schedulers independently.

        print("\nStopping DisasterGuard AI...")

        try:

            national_scheduler.stop()

            print(
                "National monitoring scheduler stopped."
            )

        except Exception:

            logger.exception(
                "National scheduler shutdown failed."
            )

        try:

            notification_scheduler.stop()

            print(
                "Notification scheduler stopped."
            )

        except Exception:

            logger.exception(
                "Notification scheduler shutdown failed."
            )

        print("Backend shutdown completed.")


# --------------------------------------------------
# FastAPI application
# --------------------------------------------------

app = FastAPI(

    title=APP_NAME,

    version=APP_VERSION,

    description=(

        "AI-powered disaster assessment, weather forecasting, "

        "regional and national disaster monitoring, "

        "RAG assistant and experimental notification system."

    ),

    lifespan=lifespan

)


# --------------------------------------------------
# API routers
# --------------------------------------------------

app.add_middleware(SecurityMiddleware)

app.include_router(model_routes.router)

app.include_router(weather_routes.router)

app.include_router(prediction_routes.router)

app.include_router(rag_routes.router)

app.include_router(intelligent_routes.router)

app.include_router(national_routes.router)

app.include_router(notification_routes.router)
app.include_router(auth_router)

# --------------------------------------------------
# Frontend static files
# --------------------------------------------------

app.mount(

    "/css",

    StaticFiles(
        directory=str(FRONTEND_DIR / "css")
    ),

    name="css"

)

app.mount(

    "/js",

    StaticFiles(
        directory=str(FRONTEND_DIR / "js")
    ),

    name="js"

)

app.mount(

    "/assets",

    StaticFiles(
        directory=str(FRONTEND_DIR / "assets")
    ),

    name="assets"

)


# --------------------------------------------------
# Frontend homepage
# --------------------------------------------------

@app.get("/", include_in_schema=False)
def frontend_home():

    return FileResponse(
        FRONTEND_DIR / "index.html"
    )


# --------------------------------------------------
# API information
# --------------------------------------------------

@app.get("/api")
def api_home():

    return {

        "application": APP_NAME,

        "version": APP_VERSION,

        "status": "running",

        "supported_disasters": DISASTER_TYPES,

        "features": [

            "Weather forecasting",

            "Flood forecast assessment",

            "Regional earthquake assessment",

            "Cyclone monitoring",

            "Landslide forecast assessment",

            "RAG disaster assistant",

            "Intelligent disaster assistant",

            "Automatic disaster monitoring",

            "Email notifications",

            "Notification history",

            "India national disaster monitoring",

            "District representative monitoring points",

            "National weather screening",

            "National disaster outlook",

            "Persistent national assessment cache",

            "Automatic national refresh"

        ],

        "documentation": "/docs",

        "health": "/health",

        "monitoring_status":
            "/api/monitoring/status",

        "national_monitoring_status":
            "/api/national/status",

        "notification_status":
            "/api/notifications/status"

    }


# --------------------------------------------------
# Backend health endpoint
# --------------------------------------------------

@app.get("/health")
def health_check():

    model_status = (
        model_loader.get_model_status()
    )

    loaded_models = len(
        model_loader.models
    )

    total_models = len(
        DISASTER_TYPES
    )

    models_healthy = (
        loaded_models == total_models
    )

    # Notification scheduler health.

    scheduler_status = (
        get_safe_scheduler_status(
            notification_scheduler
        )
    )

    scheduler_healthy = (
        scheduler_is_healthy(
            scheduler_status
        )
    )

    # National scheduler health.

    national_status = (
        get_safe_scheduler_status(
            national_scheduler
        )
    )

    national_scheduler_healthy = (
        scheduler_is_healthy(
            national_status
        )
    )

    # National snapshot availability.

    try:

        snapshot = (
            national_refresh_service.get_snapshot(
                allow_stale=True
            )
        )

        snapshot_storage_healthy = True

    except Exception:

        logger.exception(
            "National snapshot health check failed."
        )

        snapshot_storage_healthy = False

        snapshot = {

            "snapshot_available": False,

            "snapshot_status": "unavailable",

            "is_stale": None

        }

    healthy = (

        models_healthy

        and scheduler_healthy

        and national_scheduler_healthy

        and snapshot_storage_healthy

    )

    return JSONResponse(

        status_code=200 if healthy else 503,

        content={

            "status": (
                "healthy" if healthy else "degraded"
            ),

            "application": APP_NAME,

            "version": APP_VERSION,

            "models_loaded": loaded_models,

            "total_models": total_models,

            "models": model_status,

            "monitoring": {

                "enabled":
                    scheduler_status.get(
                        "enabled"
                    ),

                "running":
                    scheduler_status.get(
                        "running"
                    ),

                "dry_run":
                    scheduler_status.get(
                        "dry_run"
                    ),

                "interval_minutes":
                    scheduler_status.get(
                        "interval_minutes"
                    )

            },

            "national_monitoring": {

                "enabled":
                    national_status.get(
                        "enabled"
                    ),

                "running":
                    national_status.get(
                        "running"
                    ),

                "interval_minutes":
                    national_status.get(
                        "interval_minutes"
                    ),

                "next_run_at":
                    national_status.get(
                        "next_run_at"
                    ),

                "snapshot_available":
                    snapshot[
                        "snapshot_available"
                    ],

                "snapshot_status":
                    snapshot[
                        "snapshot_status"
                    ],

                "snapshot_is_stale":
                    snapshot[
                        "is_stale"
                    ],

                "snapshot_storage_healthy":
                    snapshot_storage_healthy

            },

            "external_services_checked": False

        }

    )


# --------------------------------------------------
# Existing notification monitoring status endpoint
# --------------------------------------------------

@app.get("/api/monitoring/status")
def monitoring_status():

    status = (
        get_safe_scheduler_status(
            notification_scheduler
        )
    )

    try:

        database = dict(
            notification_db.get_database_status()
        )

        # Do not expose local database paths.

        database.pop("database", None)

        database.pop("db_path", None)

    except Exception:

        logger.exception(
            "Notification database status unavailable."
        )

        database = {

            "status": "unavailable"

        }

    last_cycle_error = status.pop(
        "last_cycle_error",
        False
    )

    return {

        "status": (

            "success"

            if (
                status["status_available"]
                and database.get("status")
                != "unavailable"
            )

            else "partial"

        ),

        "scheduler": status,

        "last_cycle_error":
            last_cycle_error,

        "database": database,

        "disclaimer": (

            "Experimental periodic disaster monitoring. "

            "Not an official emergency warning system."

        )

    }


# --------------------------------------------------
# National monitoring status endpoint
# --------------------------------------------------

@app.get("/api/national/status")
def national_monitoring_status():

    scheduler_status = (
        get_safe_scheduler_status(
            national_scheduler
        )
    )

    try:

        refresh_status = dict(

            national_refresh_service.get_status()

        )

        refresh_error = refresh_status.pop(
            "last_error",
            None
        )

        refresh_status["last_refresh_error"] = (
            bool(refresh_error)
        )

        # Remove potential internal storage paths.

        cache_status = refresh_status.get(
            "cache_status"
        )

        if isinstance(cache_status, dict):

            cache_status = dict(cache_status)

            cache_status.pop("database", None)

            cache_status.pop("db_path", None)

            cache_status.pop("path", None)

            refresh_status["cache_status"] = (
                cache_status
            )

    except Exception:

        logger.exception(
            "National refresh status unavailable."
        )

        refresh_status = {

            "status": "unavailable",

            "snapshot_available": False

        }

    try:

        points = (
            national_refresh_service
            .get_monitoring_points()
        )

        configuration = {

            "configured_monitoring_points":

                points[
                    "configured_monitoring_points"
                ],

            "configured_states_and_territories":

                points[
                    "configured_states_and_territories"
                ],

            "coverage_type":

                points["coverage_type"]

        }

    except Exception:

        logger.exception(
            "National monitoring configuration unavailable."
        )

        configuration = {

            "configured_monitoring_points": None,

            "configured_states_and_territories": None,

            "coverage_type": None

        }

    status_available = (

        scheduler_status.get(
            "status_available", False
        )

        and refresh_status.get("status")
        != "unavailable"

        and configuration[
            "configured_monitoring_points"
        ] is not None

    )

    return {

        "status": (

            "success"

            if status_available

            else "partial"

        ),

        "country": "India",

        "monitoring_mode": "district",

        "configuration": configuration,

        "scheduler": scheduler_status,

        "refresh": refresh_status,

        "nationwide_complete_coverage": False,

        "external_services_checked": False,

        "experimental": True,

        "disclaimer": (

            "Configured monitoring points represent "

            "district sampling locations, not complete "

            "geographical coverage. National disaster "

            "assessments are experimental and are not "

            "official emergency warnings."

        )

    }
