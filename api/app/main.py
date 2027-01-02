"""FareWay API.

Run it with:  uvicorn app.main:app --reload
Then open http://localhost:8000/docs to see and try every endpoint (development only).
"""

import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.config import ALLOWED_HOSTS, ALLOWED_ORIGINS, IS_PRODUCTION
from app.db import database_is_up
from app.routes import ai, checks, drafts, expenses, preferences, profile, programs, trips
from app.security import BodySizeLimitMiddleware, RequestLogMiddleware, SecurityHeadersMiddleware

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("fareway")

app = FastAPI(
    title="FareWay API",
    # Don't publish the API's map in production (A02 Security Misconfiguration).
    docs_url=None if IS_PRODUCTION else "/docs",
    redoc_url=None,
    openapi_url=None if IS_PRODUCTION else "/openapi.json",
)

# Middleware runs from the bottom of this list to the top for each request.
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,  # only our own web app, never "*"
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "Authorization"],
    allow_credentials=True,
)
app.add_middleware(BodySizeLimitMiddleware)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS)
app.add_middleware(RequestLogMiddleware)


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    """Any unexpected error: log the details privately, show the user a generic message.

    Stack traces and internals never reach the browser (A10 Mishandling of Exceptional Conditions).
    """
    request_id = getattr(request.state, "request_id", "unknown")
    logger.exception("unhandled error id=%s path=%s", request_id, request.url.path)
    return JSONResponse(
        {"detail": "Something went wrong.", "request_id": request_id},
        status_code=500,
    )


app.include_router(expenses.router)
app.include_router(checks.router)
app.include_router(ai.router)
app.include_router(preferences.router)
app.include_router(programs.router)
app.include_router(drafts.router)
app.include_router(trips.router)
app.include_router(profile.router)


@app.get("/api/health")
def health() -> dict:
    """Quick check that the API is running and can reach the database."""
    return {"api": "ok", "database": "ok" if database_is_up() else "down"}
