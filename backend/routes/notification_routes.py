
# DisasterGuard AI - Personal Notification API Routes

import os

from threading import Lock

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
    Response
)

from backend.database.notification_db import (
    notification_db
)

from backend.notifications.notification_scheduler import (
    notification_scheduler
)

from backend.routes.auth_routes import (
    require_verified_user,
    require_same_origin
)

from backend.schemas.notification_schemas import (
    SubscriptionRequest,
    UnsubscribeRequest
)


router = APIRouter(
    prefix="/api/notifications",
    tags=["Notifications"]
)

subscription_lock = Lock()

MAX_SUBSCRIPTIONS_PER_USER = 5


# ==========================================
# CONFIGURATION
# ==========================================

def get_global_subscription_limit():

    return max(
        1,
        int(os.getenv(
            "MAX_TOTAL_ACTIVE_SUBSCRIPTIONS",
            "20"
        ))
    )


def normalize_email(email):

    return str(email or "").strip().lower()


# ==========================================
# PERSONAL SUBSCRIPTION ACCESS
# ==========================================

def get_user_subscriptions(email):

    email = normalize_email(email)

    subscribers = (
        notification_db.get_active_subscribers()
    )

    return [

        subscriber

        for subscriber in subscribers

        if normalize_email(
            subscriber.get("email")
        ) == email

    ]


def get_owned_subscriber(subscriber_id, email):

    subscriber = notification_db.get_subscriber(
        subscriber_id
    )

    if (
        subscriber is None
        or normalize_email(
            subscriber.get("email")
        ) != normalize_email(email)
    ):

        raise HTTPException(
            status_code=404,
            detail="Subscription not found."
        )

    return subscriber


# ==========================================
# SAFE SUBSCRIPTION RESPONSE
# ==========================================

def get_safe_subscriber(subscriber):

    return {

        "id": subscriber["id"],

        "name": subscriber["name"],

        "email": subscriber["email"],

        "location_name": subscriber["location_name"],

        "latitude": subscriber["latitude"],

        "longitude": subscriber["longitude"],

        "disaster_types": subscriber["disaster_types"],

        "forecast_days": subscriber["forecast_days"],

        "email_enabled": subscriber["email_enabled"],

        "sms_enabled": False,

        "active": subscriber["active"],

        "consent_at": subscriber["consent_at"],

        "created_at": subscriber["created_at"]

    }


# ==========================================
# NOTIFICATION STATUS
# ==========================================

@router.get("/status")
def get_notification_status(
    response: Response,
    user: dict = Depends(require_verified_user)
):

    response.headers["Cache-Control"] = "no-store"

    scheduler = notification_scheduler.get_status()

    subscriptions = get_user_subscriptions(
        user["email"]
    )

    automatic_email_enabled = (
        os.getenv(
            "AUTO_NOTIFICATION_ENABLED",
            "false"
        ).strip().lower() == "true"
    )

    approved_emails = {

        item.strip().lower()

        for item in os.getenv(
            "APPROVED_NOTIFICATION_EMAILS", ""
        ).split(",")

        if item.strip()

    }

    return {

        "status": "success",

        "authenticated": True,

        "user": {

            "email": user["email"],

            "verified": True

        },

        "email_available": (
            os.getenv(
                "EMAIL_ENABLED", "false"
            ).strip().lower() == "true"
        ),

        "sms_available": False,

        "automatic_email_enabled":
            automatic_email_enabled,

        "recipient_delivery_approved": (
            normalize_email(user["email"])
            in approved_emails
        ),

        "scheduler": {

            "enabled": scheduler.get("enabled"),

            "running": scheduler.get("running"),

            "interval_minutes": scheduler.get(
                "interval_minutes"
            ),

            "dry_run": scheduler.get("dry_run"),

            "next_run_at": scheduler.get(
                "next_run_at"
            ),

            "last_completed_at": scheduler.get(
                "last_completed_at"
            )

        },

        "database": {

            "active_subscribers": len(subscriptions)

        },

        "subscription_limit":
            MAX_SUBSCRIPTIONS_PER_USER,

        "experimental": True,

        "disclaimer": (
            "DisasterGuard AI notifications are experimental "
            "and are not official emergency warnings."
        )

    }


# ==========================================
# CREATE PERSONAL SUBSCRIPTION
# ==========================================

@router.post("/subscribe", status_code=201)
def subscribe(
    payload: SubscriptionRequest,
    request: Request,
    response: Response,
    user: dict = Depends(require_verified_user)
):

    require_same_origin(request)

    response.headers["Cache-Control"] = "no-store"

    # Email is obtained from the verified session.

    email = normalize_email(user["email"])

    with subscription_lock:

        all_subscribers = (
            notification_db.get_active_subscribers()
        )

        personal_subscriptions = [

            subscriber

            for subscriber in all_subscribers

            if normalize_email(
                subscriber.get("email")
            ) == email

        ]

        # Prevent duplicate location subscriptions.

        for subscriber in personal_subscriptions:

            same_location = (

                abs(
                    subscriber["latitude"]
                    - payload.latitude
                ) < 0.001

                and

                abs(
                    subscriber["longitude"]
                    - payload.longitude
                ) < 0.001

            )

            if same_location:

                raise HTTPException(
                    status_code=409,
                    detail=(
                        "You already have an active "
                        "subscription for this location."
                    )
                )

        # Individual subscription limit.

        if (
            len(personal_subscriptions)
            >= MAX_SUBSCRIPTIONS_PER_USER
        ):

            raise HTTPException(
                status_code=409,
                detail=(
                    "You have reached your maximum "
                    "of 5 active subscriptions."
                )
            )

        # Protect shared API and monitoring resources.

        if (
            len(all_subscribers)
            >= get_global_subscription_limit()
        ):

            raise HTTPException(
                status_code=503,
                detail=(
                    "Monitoring capacity is currently full. "
                    "Please try again later."
                )
            )

        try:

            subscriber = notification_db.add_subscriber(

                name=payload.name,

                email=email,

                phone=None,

                location_name=payload.location_name,

                latitude=payload.latitude,

                longitude=payload.longitude,

                disaster_types=payload.disaster_types,

                forecast_days=payload.forecast_days,

                email_enabled=True,

                sms_enabled=False,

                consent=payload.consent

            )

        except ValueError as error:

            raise HTTPException(
                status_code=400,
                detail=str(error)
            )

    return {

        "status": "success",

        "message": "Subscription created successfully.",

        "subscription": get_safe_subscriber(
            subscriber
        ),

        "email_sent": False,

        "experimental": True

    }


# ==========================================
# VIEW PERSONAL SUBSCRIPTIONS
# ==========================================

@router.get("/subscriptions")
def get_subscriptions(
    response: Response,
    user: dict = Depends(require_verified_user)
):

    response.headers["Cache-Control"] = "no-store"

    subscribers = get_user_subscriptions(
        user["email"]
    )

    subscriptions = [

        get_safe_subscriber(subscriber)

        for subscriber in subscribers

    ]

    return {

        "status": "success",

        "email": user["email"],

        "total_subscriptions": len(subscriptions),

        "subscription_limit":
            MAX_SUBSCRIPTIONS_PER_USER,

        "subscriptions": subscriptions

    }


# ==========================================
# UNSUBSCRIBE
# ==========================================

@router.post("/unsubscribe")
def unsubscribe(
    payload: UnsubscribeRequest,
    request: Request,
    response: Response,
    user: dict = Depends(require_verified_user)
):

    require_same_origin(request)

    response.headers["Cache-Control"] = "no-store"

    with subscription_lock:

        subscriber = get_owned_subscriber(

            subscriber_id=payload.subscriber_id,

            email=user["email"]

        )

        if not subscriber["active"]:

            return {

                "status": "success",

                "message": (
                    "Subscription is already inactive."
                ),

                "subscriber_id": payload.subscriber_id,

                "active": False

            }

        updated = notification_db.deactivate_subscriber(
            payload.subscriber_id
        )

        if not updated:

            raise HTTPException(
                status_code=500,
                detail="Unable to deactivate subscription."
            )

    return {

        "status": "success",

        "message": "Unsubscribed successfully.",

        "subscriber_id": payload.subscriber_id,

        "active": False

    }


# ==========================================
# PERSONAL NOTIFICATION HISTORY
# ==========================================

@router.get("/history")
def get_notification_history(
    response: Response,
    subscriber_id: int = Query(gt=0),
    limit: int = Query(
        default=50,
        ge=1,
        le=200
    ),
    user: dict = Depends(require_verified_user)
):

    response.headers["Cache-Control"] = "no-store"

    subscriber = get_owned_subscriber(

        subscriber_id=subscriber_id,

        email=user["email"]

    )

    records = notification_db.get_notification_history(

        subscriber_id=subscriber_id,

        limit=limit

    )

    history = []

    for record in records:

        history.append({

            "id": record["id"],

            "subscriber_id": record["subscriber_id"],

            "disaster_type": record["disaster_type"],

            "channel": record["channel"],

            "subject": record["subject"],

            "message": record["message"],

            "status": record["status"],

            "created_at": record["created_at"],

            "updated_at": record["updated_at"]

        })

    return {

        "status": "success",

        "subscriber_id": subscriber_id,

        "subscription_active": subscriber["active"],

        "total_records": len(history),

        "history": history,

        "disclaimer": (
            "Submitted means accepted by the email provider. "
            "It does not guarantee inbox delivery."
        )

    }
