"""Checks for uploaded receipt photos: is it really an image, is it too big, is it blurry."""

import hashlib
import io
import secrets
from pathlib import Path

from PIL import Image, ImageFilter, ImageStat, UnidentifiedImageError

from app.config import UPLOAD_DIR

# Image types we accept, recognized by the file's first bytes (not its name, which can lie).
_SIGNATURES = [
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"RIFF", "image/webp"),  # plus "WEBP" at byte 8, checked below
]

# Below this edge-strength score a photo is probably too blurry to read.
# Tuned on test images; adjust once real receipt photos are available.
BLUR_THRESHOLD = 25.0

# Stop "decompression bomb" images that are small files but huge when opened.
Image.MAX_IMAGE_PIXELS = 50_000_000


def sniff_image_type(data: bytes) -> str | None:
    for magic, kind in _SIGNATURES:
        if data.startswith(magic):
            if kind == "image/webp" and data[8:12] != b"WEBP":
                return None
            return kind
    return None


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def blur_score(data: bytes) -> float | None:
    """How sharp the photo is: the spread of edge strength. Higher is sharper."""
    try:
        with Image.open(io.BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as im:
            im.thumbnail((800, 800))
            edges = im.convert("L").filter(ImageFilter.FIND_EDGES)
            return ImageStat.Stat(edges).stddev[0]
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        return None


def save(data: bytes, content_type: str) -> str:
    """Store a photo under a random name. The original file name is never used as a path."""
    ext = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}[content_type]
    name = secrets.token_hex(16) + ext
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    (UPLOAD_DIR / name).write_bytes(data)
    return name


def path_for(file_name: str) -> Path:
    path = (UPLOAD_DIR / file_name).resolve()
    if path.parent != UPLOAD_DIR.resolve():
        raise ValueError("Bad file name")
    return path
