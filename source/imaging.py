"""Image decoding for local processing (SPEC §8.4).

Decoding: open read-only, EXIF-orient, convert to RGB and hash the original file bytes.
Preprocessing (``preprocess``): downscale only when the long side exceeds the limit, encode a
deterministic PNG and hash the exact bytes that would be sent. Originals are never written.
This module never sees an unredacted image on its own: callers pass the masked pixels of a
``RedactedImage``.
"""

from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageOps

from config import ImageError

IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg")
_FORMATS = ("PNG", "JPEG")

#: Bump when resizing or encoding changes; it is part of the cache key (SPEC §9.7).
PREPROCESS_VERSION = "1"
MIME_TYPE = "image/png"


def list_images(folder: Path) -> list[Path]:
    """PNG and JPEG files directly inside ``folder``, sorted by name."""
    try:
        entries = list(folder.iterdir())
    except OSError as exc:
        raise ImageError(f"folder not readable: {folder.name}") from exc
    return sorted(p for p in entries if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES)


def load_image(path: Path) -> tuple[Image.Image, str]:
    """Decode ``path`` read-only. Returns the oriented RGB image and the SHA-256 of the file bytes.

    An unreadable, empty, corrupt or unsupported file (only PNG and JPEG) raises ``ImageError``.
    """
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise ImageError(f"{path.name}: file not readable") from exc
    if not data:
        raise ImageError(f"{path.name}: file is empty")
    try:
        with Image.open(io.BytesIO(data)) as opened:
            if opened.format not in _FORMATS:
                raise ImageError(f"{path.name}: unsupported format (PNG and JPEG only)")
            oriented = ImageOps.exif_transpose(opened)
            image = oriented.convert("RGB")
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise ImageError(f"{path.name}: not a readable image") from exc
    if image.width == 0 or image.height == 0:
        raise ImageError(f"{path.name}: image has no pixels")
    return image, hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class Preprocessed:
    """The exact bytes to send: a PNG, its SHA-256, size and whether it was downscaled."""

    png: bytes = field(repr=False)
    sha256: str
    width: int
    height: int
    scaled: bool


def preprocess(image: Image.Image, max_side: int) -> Preprocessed:
    """Downscale (LANCZOS) only if the long side exceeds ``max_side``, then encode a PNG.

    The encoding is deterministic: RGB, no metadata, no optimisation, so the same pixels
    always give the same bytes and hash. The input image is not modified.
    """
    if max_side < 1:
        raise ImageError("max_side must be at least 1")
    rgb = image.convert("RGB")
    long_side = max(rgb.size)
    scaled = long_side > max_side
    if scaled:
        ratio = max_side / long_side
        size = (max(1, round(rgb.width * ratio)), max(1, round(rgb.height * ratio)))
        rgb = rgb.resize(size, Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    rgb.save(buffer, format="PNG", optimize=False)
    data = buffer.getvalue()
    return Preprocessed(data, hashlib.sha256(data).hexdigest(), rgb.width, rgb.height, scaled)
