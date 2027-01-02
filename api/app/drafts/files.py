"""Checks for uploaded receipts: what kind of file it really is, turning it into a preview
image, and whether the photo is blurry.

Accepted: JPEG, PNG, WebP, HEIC/HEIF (iPhone photos), and PDF. The original file is kept
as the receipt of record. HEIC and PDF also get a JPEG preview, because most browsers
can't show HEIC and a PDF isn't an image.
"""

import hashlib
import io
import secrets
from dataclasses import dataclass
from pathlib import Path

import pillow_heif
import pypdfium2
from PIL import Image, ImageFilter, ImageOps, ImageStat, UnidentifiedImageError

from app.config import UPLOAD_DIR

pillow_heif.register_heif_opener()

# Stop "decompression bomb" images that are small files but huge when opened.
Image.MAX_IMAGE_PIXELS = 50_000_000

# Below this edge-strength score a photo is probably too blurry to read.
# Tuned on test images; adjust once real receipt photos are available.
BLUR_THRESHOLD = 25.0

_HEIF_BRANDS = {b"heic", b"heix", b"hevc", b"hevx", b"heim", b"heis", b"hevm", b"hevs", b"mif1", b"msf1", b"heif"}

EXTENSIONS = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/heic": ".heic",
    "application/pdf": ".pdf",
}

# Pillow may only open these formats, whatever a file claims to be.
_PILLOW_FORMATS = ["JPEG", "PNG", "WEBP", "HEIF"]


def sniff_type(data: bytes) -> str | None:
    """Recognize the file by its first bytes, not its name (names can lie)."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "image/webp"
    if data[4:8] == b"ftyp" and data[8:12] in _HEIF_BRANDS:
        return "image/heic"
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    return None


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass
class Prepared:
    preview: bytes  # an image a browser can show: the original, or a JPEG made from it
    preview_type: str
    pages: int = 1


class UnreadableFile(Exception):
    pass


def _to_jpeg(im: Image.Image) -> bytes:
    im = ImageOps.exif_transpose(im)  # phone photos are often stored sideways
    im.thumbnail((2000, 2000))
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=85)
    return buf.getvalue()


def prepare(data: bytes, kind: str) -> Prepared:
    """Make the browser preview, or raise UnreadableFile if the file can't be opened."""
    try:
        if kind == "application/pdf":
            pdf = pypdfium2.PdfDocument(data)
            try:
                pages = len(pdf)
                if pages == 0:
                    raise UnreadableFile("empty PDF")
                page = pdf[0]
                image = page.render(scale=150 / 72).to_pil()  # 150 dpi is plenty to read
                page.close()
            finally:
                pdf.close()
            return Prepared(preview=_to_jpeg(image), preview_type="image/jpeg", pages=pages)

        with Image.open(io.BytesIO(data), formats=_PILLOW_FORMATS) as im:
            im.load()
            if kind == "image/heic":
                return Prepared(preview=_to_jpeg(im), preview_type="image/jpeg")
        return Prepared(preview=data, preview_type=kind)
    except UnreadableFile:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError, pypdfium2.PdfiumError) as exc:
        raise UnreadableFile(str(exc)) from None


def blur_score(image: bytes) -> float | None:
    """How sharp a preview image is: the spread of edge strength. Higher is sharper."""
    try:
        with Image.open(io.BytesIO(image), formats=_PILLOW_FORMATS) as im:
            im.thumbnail((800, 800))
            edges = im.convert("L").filter(ImageFilter.FIND_EDGES)
            return ImageStat.Stat(edges).stddev[0]
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        return None


def save(data: bytes, content_type: str) -> str:
    """Store a file under a random name. The uploaded file name is never used as a path."""
    name = secrets.token_hex(16) + EXTENSIONS.get(content_type, ".bin")
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    (UPLOAD_DIR / name).write_bytes(data)
    return name


def path_for(file_name: str) -> Path:
    path = (UPLOAD_DIR / file_name).resolve()
    if path.parent != UPLOAD_DIR.resolve():
        raise ValueError("Bad file name")
    return path
