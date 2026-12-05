"""Image loading tests. Synthetic images only, written to a temporary folder."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
from PIL import Image

from config import ImageError
from imaging import list_images, load_image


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
