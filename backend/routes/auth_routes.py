
# DisasterGuard AI - Authentication API Routes

import os

from fastapi import (
    APIRouter,
    HTTPException,
    Request,
    Response
)

from backend.auth.otp_service import otp_service

from backend.schemas.auth_schemas import (
    SendOTPRequest,
    VerifyOTPRequest
)


router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"]
)


COOKIE_NAME = "disasterguard_session"


# ==========================================
# CLIENT IP
# ==========================================

def get_client_ip(request: Request):

    if request.client:

        return request.client.host

    return "unknown"


# ==========================================
# SAME-ORIGIN PROTECTION
# ==========================================

def require_same_origin(request: Request):

    origin = request.headers.get("origin")

    expected_origin = os.getenv(
        "AUTH_ALLOWED_ORIGIN",
        "http://127.0.0.1:8000"
    ).rstrip("/")

    if origin != expected_origin:

        raise HTTPException(
            status_code=403,
            detail="Request origin is not allowed."
        )

    content_type = request.headers.get(
        "content-type", ""
    ).split(";")[0].strip().lower()

    if content_type != "application/json":

        raise HTTPException(
            status_code=415,
            detail="JSON content type required."
        )


# ==========================================
# AUTHENTICATION CONFIGURATION
# ==========================================

def require_auth_ready():

    status = otp_service.get_status()

    if not status["secret_configured"]:

        raise HTTPException(
            status_code=503,
            detail="Authentication is unavailable."
        )

    if (
        status["public_enabled"]
        and not status["cookie_secure"]
    ):

        raise HTTPException(
            status_code=503,
            detail="Secure authentication is unavailable."
        )


# ==========================================
# ERROR HANDLING
# ==========================================

def handle_auth_error(result):

    reason = result.get("reason", "unknown")

    if reason in {"rate_limit", "cooldown"}:

        retry_after = max(
            1,
            int(result.get("retry_after", 60))
        )

        raise HTTPException(
            status_code=429,
            detail="Too many requests. Try again later.",
            headers={
                "Retry-After": str(retry_after)
            }
        )

    if reason == "recipient_not_allowed":

        raise HTTPException(
            status_code=403,
            detail=(
                "Email verification is currently "
                "restricted to approved test users."
            )
        )

    if reason == "email_failed":

        raise HTTPException(
            status_code=503,
            detail="Unable to send verification email."
        )

    raise HTTPException(
        status_code=400,
        detail=(
            "Verification failed. Check your code "
            "or request a new one."
        )
    )


# ==========================================
# REQUIRE VERIFIED USER
# ==========================================

def require_verified_user(request: Request):

    require_auth_ready()

    token = request.cookies.get(COOKIE_NAME)

    session = otp_service.get_session(token)

    if not session:

        raise HTTPException(
            status_code=401,
            detail="Email verification required."
        )

    return session


# ==========================================
# AUTHENTICATION STATUS
# ==========================================

@router.get("/status")
def get_auth_status(response: Response):

    response.headers["Cache-Control"] = "no-store"

    status = otp_service.get_status()

    available = status["secret_configured"] and (
        not status["public_enabled"]
        or status["cookie_secure"]
    )

    return {

        "status": "success",

        "authentication_available": available,

        "authentication_type": "email_otp",

        "password_required": False,

        "otp_length": status["otp_length"],

        "otp_expiry_seconds": status[
            "otp_expiry_seconds"
        ],

        "resend_seconds": status["resend_seconds"],

        "public_enabled": status["public_enabled"]

    }


# ==========================================
# SEND OTP
# ==========================================

@router.post("/send-otp")
def send_otp(
    payload: SendOTPRequest,
    request: Request,
    response: Response
):

    require_same_origin(request)

    require_auth_ready()

    response.headers["Cache-Control"] = "no-store"

    result = otp_service.send_otp(

        email=payload.email,

        client_ip=get_client_ip(request)

    )

    if not result["success"]:

        handle_auth_error(result)

    return {

        "status": "success",

        "message": (
            "Verification code submitted by email."
        ),

        "expires_in": result["expires_in"],

        "resend_after": result["resend_after"]

    }


# ==========================================
# VERIFY OTP AND CREATE SESSION
# ==========================================

@router.post("/verify-otp")
def verify_otp(
    payload: VerifyOTPRequest,
    request: Request,
    response: Response
):

    require_same_origin(request)

    require_auth_ready()

    response.headers["Cache-Control"] = "no-store"

    result = otp_service.verify_otp(

        email=payload.email,

        otp=payload.otp,

        client_ip=get_client_ip(request)

    )

    if not result["success"]:

        handle_auth_error(result)

    settings = otp_service.get_settings()

    # Invalidate any previous browser session.

    old_token = request.cookies.get(COOKIE_NAME)

    if old_token:

        otp_service.logout(old_token)

    # Store the new session in an HttpOnly cookie.

    response.set_cookie(

        key=COOKIE_NAME,

        value=result["session_token"],

        max_age=settings["session_expiry_seconds"],

        httponly=True,

        secure=settings["cookie_secure"],

        samesite="strict",

        path="/"

    )

    # Never return the raw session token in JSON.

    return {

        "status": "success",

        "message": "Email verified successfully.",

        "authenticated": True,

        "user": {

            "email": result["email"],

            "verified": True

        },

        "expires_at": result["expires_at"]

    }


# ==========================================
# GET CURRENT VERIFIED USER
# ==========================================

@router.get("/me")
def get_current_user(
    request: Request,
    response: Response
):

    response.headers["Cache-Control"] = "no-store"

    session = require_verified_user(request)

    return {

        "status": "success",

        "authenticated": True,

        "user": {

            "email": session["email"],

            "verified": True

        },

        "expires_at": session["expires_at"]

    }


# ==========================================
# LOGOUT
# ==========================================

@router.post("/logout")
def logout(
    request: Request,
    response: Response
):

    require_same_origin(request)

    response.headers["Cache-Control"] = "no-store"

    token = request.cookies.get(COOKIE_NAME)

    if token:

        otp_service.logout(token)

    response.delete_cookie(

        key=COOKIE_NAME,

        path="/",

        httponly=True,

        secure=otp_service.get_settings()[
            "cookie_secure"
        ],

        samesite="strict"

    )

    return {

        "status": "success",

        "authenticated": False,

        "message": "Logged out successfully."

    }
