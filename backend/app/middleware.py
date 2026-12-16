"""Middleware for attaching a request ID to every API response."""
import re
import uuid

from starlette.middleware.base import BaseHTTPMiddleware

REQUEST_ID_HEADER = "X-Request-ID"
_VALID_REQUEST_ID = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Reuse a valid incoming X-Request-ID, or generate a new UUID4, and set it on the response."""

    async def dispatch(self, request, call_next):
        incoming = request.headers.get(REQUEST_ID_HEADER, "")
        if _VALID_REQUEST_ID.match(incoming):
            request_id = incoming
        else:
            request_id = str(uuid.uuid4())
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers[REQUEST_ID_HEADER] = request_id
        return response


class NoStoreCacheControlMiddleware(BaseHTTPMiddleware):
    """Set Cache-Control: no-store on responses unless the route already set its own value."""

    async def dispatch(self, request, call_next):
        response = await call_next(request)
        if "Cache-Control" not in response.headers:
            response.headers["Cache-Control"] = "no-store"
        return response