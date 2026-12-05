"""Image loading tests. Synthetic images only, written to a temporary folder."""

from __future__ import annotations

import hashlib
import io
from pathlib import Path

import pytest
from PIL import Image

from config import ImageError
from imaging import PREPROCESS_VERSION, list_images, load_image, preprocess


def write(path: Path, size: tuple[int, int] = (20, 10), fmt: str = "PNG") -> Path:
    Image.new("RGB", size, (10, 20, 30)).save(path, format=fmt)
    return path


def test_list_images_keeps_png_and_jpeg_sorted(tmp_path: Path) -> None:
    write(tmp_path / "b.png")
    write(tmp_path / "a.JPG", fmt="JPEG")
    (tmp_path / "notes.txt").write_text("x")
    (tmp_path / "sub.png").mkdir()
    assert [p.name for p in list_images(tmp_path)] == ["a.JPG", "b.png"]


def test_list_images_reports_an_unreadable_folder(tmp_path: Path) -> None:
    with pytest.raises(ImageError):
        list_images(tmp_path / "missing")


def test_load_image_returns_rgb_and_the_file_hash(tmp_path: Path) -> None:
    path = write(tmp_path / "a.png", (20, 10))
    image, digest = load_image(path)
    assert image.mode == "RGB" and image.size == (20, 10)
    assert digest == hashlib.sha256(path.read_bytes()).hexdigest()


def test_load_image_applies_exif_orientation(tmp_path: Path) -> None:
    path = tmp_path / "r.jpg"
    img = Image.new("RGB", (20, 10), (1, 2, 3))
    exif = Image.Exif()
    exif[0x0112] = 6  # rotate 90 clockwise on display
    img.save(path, format="JPEG", exif=exif)
    image, _ = load_image(path)
    assert image.size == (10, 20)


def test_load_image_never_changes_the_file(tmp_path: Path) -> None:
    path = write(tmp_path / "a.png")
    before = path.read_bytes()
    load_image(path)
    assert path.read_bytes() == before


@pytest.mark.parametrize("content", [b"", b"not an image", b"\x89PNG\r\n\x1a\ntruncated"])
def test_unreadable_files_raise(tmp_path: Path, content: bytes) -> None:
    path = tmp_path / "bad.png"
    path.write_bytes(content)
    with pytest.raises(ImageError):
        load_image(path)


def test_unsupported_formats_raise(tmp_path: Path) -> None:
    path = write(tmp_path / "a.png", fmt="GIF")
    with pytest.raises(ImageError, match="unsupported format"):
        load_image(path)


def test_a_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(ImageError, match="not readable"):
        load_image(tmp_path / "nope.png")


# ------------------------------------------------------------------ preprocessing


def test_preprocess_leaves_a_small_image_unscaled_and_hashes_the_bytes() -> None:
    image = Image.new("RGB", (30, 20), (9, 9, 9))
    result = preprocess(image, 100)
    assert (result.width, result.height, result.scaled) == (30, 20, False)
    assert result.png.startswith(b"\x89PNG")
    assert result.sha256 == hashlib.sha256(result.png).hexdigest()
    assert PREPROCESS_VERSION


def test_preprocess_downscales_only_the_long_side_and_keeps_the_ratio() -> None:
    result = preprocess(Image.new("RGB", (400, 200), (1, 2, 3)), 100)
    assert (result.width, result.height, result.scaled) == (100, 50, True)
    tall = preprocess(Image.new("RGB", (100, 500), (1, 2, 3)), 250)
    assert (tall.width, tall.height) == (50, 250)


def test_preprocess_is_deterministic_and_does_not_touch_the_input() -> None:
    image = Image.new("RGB", (64, 48), (200, 100, 50))
    before = image.tobytes()
    first, second = preprocess(image, 32), preprocess(image, 32)
    assert first.png == second.png and first.sha256 == second.sha256
    assert image.tobytes() == before and image.size == (64, 48)
    assert preprocess(image, 32).sha256 != preprocess(image, 48).sha256


def test_preprocess_encodes_no_metadata_and_rejects_a_bad_limit() -> None:
    result = preprocess(Image.new("RGBA", (10, 10), (1, 2, 3, 4)), 100)
    decoded = Image.open(io.BytesIO(result.png))
    assert decoded.mode == "RGB" and not decoded.info.get("exif")
    with pytest.raises(ImageError):
        preprocess(Image.new("RGB", (4, 4)), 0)
