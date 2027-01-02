"""Encryption for sensitive values we have to keep, like Known Traveler Numbers.

They're encrypted before they touch the database, and only the last 4 characters are
ever sent back to the browser. The key comes from FIELD_ENCRYPTION_KEY, never from code.

Make a key with:
    python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
"""

import base64
import hashlib
import logging
import os

from cryptography.fernet import Fernet, InvalidToken

from app.config import IS_PRODUCTION

logger = logging.getLogger("fareway")

# Local development only: a fixed, publicly known key so the app runs without setup.
# Anything encrypted with it is NOT protected. Production refuses to use it.
_DEV_KEY = base64.urlsafe_b64encode(hashlib.sha256(b"fareway-local-dev-only").digest())


def _fernet() -> Fernet:
    key = os.getenv("FIELD_ENCRYPTION_KEY")
    if key:
        return Fernet(key.encode())
    if IS_PRODUCTION:
        raise RuntimeError("FIELD_ENCRYPTION_KEY must be set in production")
    logger.warning("FIELD_ENCRYPTION_KEY not set: using the local development key")
    return Fernet(_DEV_KEY)


def encrypt(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt(token: str) -> str:
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken:
        raise ValueError("Could not decrypt value (wrong or rotated key)") from None


def last4(value: str) -> str:
    return value[-4:]
