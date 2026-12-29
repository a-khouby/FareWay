"""App settings, read from environment variables.

Secrets and per-environment values never live in code. Locally they come from
a .env file (which git ignores); when deployed, from the host's settings.
"""

import os


def _list(name: str, default: str) -> list[str]:
    return [item.strip() for item in os.getenv(name, default).split(",") if item.strip()]


# "development" or "production". Production turns on stricter behavior.
ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
IS_PRODUCTION = ENVIRONMENT == "production"

# Which websites may call the API from a browser (CORS).
ALLOWED_ORIGINS = _list("ALLOWED_ORIGINS", "http://localhost:5173")

# Which host names the API answers to (blocks Host-header attacks).
ALLOWED_HOSTS = _list("ALLOWED_HOSTS", "localhost,127.0.0.1,testserver")

# Largest request body we accept, in bytes (1 MB). Receipt uploads get their own limit later.
MAX_BODY_BYTES = int(os.getenv("MAX_BODY_BYTES", str(1_000_000)))
