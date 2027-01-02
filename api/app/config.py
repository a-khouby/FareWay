"""App settings, read from environment variables.

Secrets and per-environment values never live in code. Locally they come from
a .env file (which git ignores); when deployed, from the host's settings.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# For local development, read a .env file from the FareWay folder if there is one.
# Production never reads it: settings there come only from the host. Real environment
# variables always win over the file.
if os.getenv("ENVIRONMENT") != "production":
    load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=False)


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

# Where uploaded receipt photos are stored. Kept outside the web app, never served directly.
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", str(Path(__file__).resolve().parents[1] / "uploads")))

# Limits for receipt and spreadsheet uploads.
MAX_UPLOAD_FILES = 25
MAX_FILE_BYTES = 10_000_000  # 10 MB per photo
MAX_UPLOAD_BYTES = 60_000_000  # 60 MB per upload batch
MAX_SHEET_ROWS = 1000
