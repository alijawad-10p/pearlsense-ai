"""Image decoding for local processing (SPEC §8.4).

Only decoding is implemented so far: open read-only, EXIF-orient, convert to RGB and hash
the original file bytes. Resizing, encoding and ``PREPROCESS_VERSION`` arrive with the
extractor. Originals are never written.
"""

from __future__ import annotations

import hashlib
import io
from pathlib import Path

from PIL import Image, ImageOps

from config import ImageError

IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg")
_FORMATS = ("PNG", "JPEG")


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
