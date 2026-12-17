# DisasterGuard AI - API Security Middleware

import os
import time
import asyncio

from collections import OrderedDict, deque
from threading import Lock

from starlette.responses import JSONResponse


class SecurityMiddleware:

    MAX_BODY_SIZE = 64 * 1024
    MAX_CLIENTS = 10000
    WINDOW_SECONDS = 60

    def __init__(self, app):

        self.app = app
        self.requests = OrderedDict()
        self.lock = Lock()
        self.expensive_requests = asyncio.Semaphore(2)

    @staticmethod
    def production_mode():

        return os.getenv(
            "APP_ENV", "development"
        ).strip().lower() == "production"

    @staticmethod
    def get_limit(path):

        if path.startswith("/api/auth/"):
            return 30

        if path.startswith("/api/intelligent/"):
            return 5

        if path.startswith("/api/rag/"):
            return 5

        if path == "/api/national/ai-summary":
            return 3

        if path == "/api/assessment":
            return 6

        if path == "/api/weather":
            return 15

        if path.startswith("/api/notifications/"):
            return 30

        return 120

    def allow_request(self, client, path):

        now = time.monotonic()

        key = (client, path)

        with self.lock:

            if key not in self.requests:

                if len(self.requests) >= self.MAX_CLIENTS:

                    oldest_key, oldest = next(
                        iter(self.requests.items())
                    )

                    if oldest and now - oldest[-1] < 60:
                        return False

                    self.requests.pop(oldest_key)

                self.requests[key] = deque()

            history = self.requests[key]

            while history and (
                now - history[0] >= self.WINDOW_SECONDS
            ):
                history.popleft()

            if len(history) >= self.get_limit(path):
                return False

            history.append(now)

            self.requests.move_to_end(key)

            return True

    async def __call__(self, scope, receive, send):

        if scope["type"] != "http":

            await self.app(scope, receive, send)
            return

        path = scope.get("path", "").rstrip("/") or "/"
        method = scope.get("method", "GET")

        production = self.production_mode()

        async def secure_send(message):

            if message["type"] == "http.response.start":

                headers = list(
                    message.get("headers", [])
                )

                security_headers = {
                    b"x-content-type-options": b"nosniff",
                    b"x-frame-options": b"DENY",
                    b"referrer-policy": b"strict-origin-when-cross-origin",
                    b"permissions-policy": (
                        b"camera=(), microphone=(), "
                        b"geolocation=(self)"
                    )
                }

                if production:
                    security_headers[
                        b"strict-transport-security"
                    ] = b"max-age=31536000"

                if (
                    path.startswith("/api/auth/")
                    or path.startswith("/api/notifications/")
                ):
                    security_headers[
                        b"cache-control"
                    ] = b"no-store"

                headers = [
                    (key, value)
                    for key, value in headers
                    if key.lower() not in security_headers
                ]

                headers.extend(
                    security_headers.items()
                )

                message["headers"] = headers

            await send(message)

        async def reject(status, detail, headers=None):

            response = JSONResponse(
                status_code=status,
                content={"detail": detail},
                headers=headers
            )

            await response(scope, receive, secure_send)

        # Require HTTPS in production.
        # Health checks remain available internally.

        if (
            production
            and scope.get("scheme") != "https"
            and path != "/health"
        ):

            await reject(403, "HTTPS is required.")
            return

        # Prevent public manual national refreshes.

        if (
            production
            and path.rstrip("/") in {
                "/api/national/refresh",
                "/api/national/ai-summary"
            }
        ):

            await reject(
                403,
                "National monitoring refresh is managed "
                "by the server."
            )

            return

        # Hide internal notification monitoring details.

        if (
            production
            and path == "/api/monitoring/status"
        ):

            await reject(
                403,
                "Internal monitoring endpoint."
            )

            return

        # Limit API requests per client and endpoint.

        if path.startswith("/api/"):

            client = scope.get("client")

            client_ip = (
                client[0] if client else "unknown"
            )

            if not self.allow_request(client_ip, path):

                await reject(
                    429,
                    "Too many requests. Try again later.",
                    {"Retry-After": "60"}
                )

                return

        # Enforce actual request body size.

        if method in {"POST", "PUT", "PATCH", "DELETE"}:

            body = bytearray()

            while True:

                try:
                    message = await asyncio.wait_for(
                        receive(),
                        timeout=10
                    )
                except asyncio.TimeoutError:
                    await reject(
                        408,
                        "Request body timed out."
                    )
                    return

                if message["type"] == "http.disconnect":
                    return

                body.extend(
                    message.get("body", b"")
                )

                if len(body) > self.MAX_BODY_SIZE:

                    await reject(
                        413,
                        "Request body is too large."
                    )

                    return

                if not message.get("more_body", False):
                    break

            original_receive = receive
            delivered = False

            async def replay_receive():

                nonlocal delivered

                if not delivered:

                    delivered = True

                    return {
                        "type": "http.request",
                        "body": bytes(body),
                        "more_body": False
                    }

                return await original_receive()

            receive = replay_receive

        # Restrict simultaneous expensive operations.

        expensive = (
            path.startswith("/api/intelligent/")
            or path.startswith("/api/rag/")
            or path == "/api/assessment"
            or path == "/api/weather"
            or path == "/api/national/ai-summary"
        )

        if expensive:

            try:

                await asyncio.wait_for(
                    self.expensive_requests.acquire(),
                    timeout=0.5
                )

            except asyncio.TimeoutError:

                await reject(
                    503,
                    "Server is busy. Please try again.",
                    {"Retry-After": "10"}
                )

                return

            try:

                await self.app(
                    scope, receive, secure_send
                )

            finally:

                self.expensive_requests.release()

        else:

            await self.app(
                scope, receive, secure_send
            )