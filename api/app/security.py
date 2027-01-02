"""Security middleware: protective headers, request size limits, and request logging.

Each piece maps to an OWASP Top 10:2025 risk (see SECURITY.md).
"""

import logging
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.config import IS_PRODUCTION, MAX_BODY_BYTES, MAX_UPLOAD_BYTES

# Upload endpoints get a bigger limit; every other request keeps the small one.
UPLOAD_PATHS = ("/api/drafts/photos", "/api/drafts/spreadsheet")

logger = logging.getLogger("fareway")


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Adds headers that tell browsers to lock things down (A02 Security Misconfiguration)."""

    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        headers = response.headers
        headers["X-Content-Type-Options"] = "nosniff"
        headers["X-Frame-Options"] = "DENY"
        headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        headers["Cross-Origin-Opener-Policy"] = "same-origin"
        # The interactive docs page needs scripts; every other API response is plain JSON.
        if not request.url.path.startswith(("/docs", "/redoc", "/openapi.json")):
            headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
            headers["Cache-Control"] = "no-store"
        if IS_PRODUCTION:
            headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
        return response


class BodySizeLimitMiddleware(BaseHTTPMiddleware):
    """Rejects oversized requests before reading them (A10 Mishandling of Exceptional Conditions)."""

    async def dispatch(self, request: Request, call_next) -> Response:
        length = request.headers.get("content-length")
        if length is not None:
            if not length.isdigit():
                return JSONResponse({"detail": "Invalid Content-Length"}, status_code=400)
            limit = MAX_UPLOAD_BYTES if request.url.path in UPLOAD_PATHS else MAX_BODY_BYTES
            if int(length) > limit:
                return JSONResponse({"detail": "Request too large"}, status_code=413)
        return await call_next(request)


class RequestLogMiddleware(BaseHTTPMiddleware):
    """Logs every request with an ID so problems can be traced (A09 Logging & Alerting Failures).

    Only method, path, status, and timing are logged: never bodies, tokens, or personal data.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = uuid.uuid4().hex[:12]
        request.state.request_id = request_id
        start = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - start) * 1000
        logger.info(
            "request id=%s method=%s path=%s status=%s ms=%.1f",
            request_id,
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
        )
        response.headers["X-Request-ID"] = request_id
        return response
