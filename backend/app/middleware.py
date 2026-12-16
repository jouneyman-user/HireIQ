"""Middleware for attaching a request ID and Cache-Control: no-store to every API response."""
import re
import uuid

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Message, Receive, Scope, Send

REQUEST_ID_HEADER = "X-Request-ID"
VALID_REQUEST_ID = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


class RequestIDMiddleware:
    """Reuse a valid incoming X-Request-ID, or generate a new UUID4, and set it on the response.

    Pure ASGI middleware (not BaseHTTPMiddleware) so the ASGI scope stays untouched
    for routes that read request.state.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming = Headers(scope=scope).get(REQUEST_ID_HEADER, "")
        if VALID_REQUEST_ID.match(incoming):
            request_id = incoming
        else:
            request_id = str(uuid.uuid4())

        if scope.get("state") is None:
            scope["state"] = {}
        scope["state"]["request_id"] = request_id

        async def send_with_request_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = message.setdefault("headers", [])
                for index, (name, _) in enumerate(headers):
                    if name == REQUEST_ID_HEADER.lower().encode("latin-1"):
                        headers[index] = (name, request_id.encode("latin-1"))
                        break
                else:
                    headers.append((REQUEST_ID_HEADER.lower().encode("latin-1"), request_id.encode("latin-1")))
            await send(message)

        await self.app(scope, receive, send_with_request_id)


class NoStoreCacheControlMiddleware:
    """Set Cache-Control: no-store on responses unless the route already set its own value.

    Pure ASGI middleware (not BaseHTTPMiddleware) so it can wrap the outermost
    ServerErrorMiddleware and stamp headers even on 500 responses generated
    after an unhandled exception.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_no_store(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = message.setdefault("headers", [])
                for name, _ in headers:
                    if name == b"cache-control":
                        break
                else:
                    headers.append((b"cache-control", b"no-store"))
            await send(message)

        await self.app(scope, receive, send_with_no_store)