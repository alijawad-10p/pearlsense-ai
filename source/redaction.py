"""Redaction gate: reviewed mask registry, fail-closed checks, ``RedactedImage`` (SPEC §3, §8).

No image may reach a model API unless it passes through :func:`redact`, which needs a
redaction entry that Ali reviewed by hand (``reviewed: true``). This module never sets
``reviewed``, never writes the registry, and has no bypass, flag or override. Every
problem raises ``RedactionError`` and the caller makes no API call.

The registry holds coordinates and hashes only, never image content. Coordinates are
integer pixels of the original after EXIF orientation and before resizing, as half-open
boxes ``[x0, y0, x1, y1)``; the caller passes the already-oriented image.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Annotated, Literal, Self

from PIL import Image, ImageDraw
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    RootModel,
    StringConstraints,
    ValidationError,
    model_validator,
)

from config import MASKED_DIR, REDACTION_CONFIG_PATH, RedactionError

#: The only reviewer whose approval the gate accepts (SPEC §3 item 7: Ali sets `reviewed`).
APPROVER = "Ali"
Reason = Literal[
    "meter_photo_overlay",
    "reader_name",
    "gps",
    "timestamp",
    "handwriting",
    "stamp",
    "consumer_number",
    "reference_id",
    "meter_identifier",
    "other",
]
#: SPEC §8.1: valid for ``exceptions`` only (A7); never for a mask region.
ExceptionReason = Literal[
    "meter_photo_overlay",
    "reader_name",
    "gps",
    "timestamp",
    "handwriting",
    "stamp",
    "consumer_number",
    "reference_id",
    "meter_identifier",
    "other",
    "numeric_annotation_over_printed_value",
]
Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
BillId = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_\-]{1,64}$")]
_BLACK = (0, 0, 0)
_SHA_RE = re.compile(r"^[0-9a-f]{64}$")
_NAME_RE = re.compile(r"^[A-Za-z0-9_\-]{1,64}$")


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class _Box(_Strict):
    box: tuple[int, int, int, int]

    @model_validator(mode="after")
    def _box_is_sane(self) -> Self:
        x0, y0, x1, y1 = self.box
        if min(self.box) < 0:
            raise ValueError("box coordinates must not be negative")
        if x1 <= x0 or y1 <= y0:
            raise ValueError("box must have x1 > x0 and y1 > y0")
        return self


class Region(_Box):
    """A box that is painted black, and why."""

    reason: Reason


class ExceptionRegion(_Box):
    """A reviewed box deliberately left unmasked (A7). Never applied as a mask."""

    reason: ExceptionReason


class Entry(_Strict):
    """The review record for one image. New entries are ``reviewed: false`` (SPEC §8.1)."""

    original_sha256: Sha256
    width: Annotated[int, Field(gt=0)]
    height: Annotated[int, Field(gt=0)]
    reviewed: bool
    reviewed_by: str | None = None
    reviewed_on: str | None = None
    regions: list[Region]
    exceptions: list[ExceptionRegion] = Field(default_factory=list)

    @model_validator(mode="after")
    def _approval_is_consistent(self) -> Self:
        if not self.reviewed:
            if self.reviewed_by is not None or self.reviewed_on is not None:
                raise ValueError("an unreviewed entry must not carry reviewed_by or reviewed_on")
            return self
        if self.reviewed_by != APPROVER:
            raise ValueError(f"a reviewed entry needs reviewed_by == {APPROVER!r}")
        try:
            when = date.fromisoformat(self.reviewed_on or "")
        except ValueError as exc:
            raise ValueError("a reviewed entry needs reviewed_on as YYYY-MM-DD") from exc
        if when > date.today():
            raise ValueError("reviewed_on must not be in the future")
        return self

    @model_validator(mode="after")
    def _boxes_fit_the_image(self) -> Self:
        for region in (*self.regions, *self.exceptions):
            if region.box[2] > self.width or region.box[3] > self.height:
                raise ValueError("box extends outside the image")
        return self


class RedactionConfig(RootModel[dict[BillId, Entry]]):
    """The registry, ``bill_id`` to ``Entry``, validated as a unit (one bad entry fails all)."""

    model_config = ConfigDict(strict=True, frozen=True)

    @model_validator(mode="after")
    def _hashes_are_unique(self) -> Self:
        hashes = [entry.original_sha256 for entry in self.root.values()]
        if len(hashes) != len(set(hashes)):
            raise ValueError("two entries share one original_sha256")
        return self

    @property
    def entries(self) -> dict[str, Entry]:
        """The entries keyed by ``bill_id``."""
        return dict(self.root)

    def find(self, original_sha256: str, bill_id: str | None = None) -> tuple[str, Entry]:
        """Return ``(bill_id, entry)`` for an image, or raise ``RedactionError``.

        A ``bill_id`` that has an entry must match the image's hash: a different file under a
        known name never falls back to another entry. Without a usable ``bill_id`` the hash
        decides.
        """
        if bill_id is not None and bill_id in self.root:
            entry = self.root[bill_id]
            if entry.original_sha256 != original_sha256:
                raise RedactionError(f"{bill_id}: image hash does not match its redaction entry")
            return bill_id, entry
        for key, entry in self.root.items():
            if entry.original_sha256 == original_sha256:
                return key, entry
        raise RedactionError(
            f"{bill_id or 'image'}: no redaction entry, so the image will not be sent"
        )

    def counts(self) -> tuple[int, int]:
        """``(reviewed, pending)`` entry counts, for status displays."""
        reviewed = sum(1 for entry in self.root.values() if entry.reviewed)
        return reviewed, len(self.root) - reviewed


def parse_config(text: str) -> RedactionConfig:
    """Validate registry JSON text. Any problem raises ``RedactionError`` (fail closed)."""
    try:
        return RedactionConfig.model_validate_json(text)
    except ValidationError as exc:
        details = "; ".join(
            f"{'.'.join(str(part) for part in err['loc'])}: {err['msg']}" for err in exc.errors()
        )
        raise RedactionError(f"invalid redaction configuration: {details}") from exc


def load_config(path: Path = REDACTION_CONFIG_PATH) -> RedactionConfig:
    """Read and validate the registry file. A missing or unreadable file is an error."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise RedactionError(f"redaction configuration not readable: {path.name}") from exc
    return parse_config(text)


def entry_sha256(entry: Entry) -> str:
    """Hash of the canonical JSON of one entry, so records show which review they used."""
    canonical = json.dumps(
        entry.model_dump(mode="json"), sort_keys=True, separators=(",", ":"), ensure_ascii=True
    )
    return hashlib.sha256(canonical.encode("ascii")).hexdigest()


_TOKEN = object()  # only this module holds it, so only this module can build a RedactedImage


@dataclass(frozen=True)
class RedactedImage:
    """A masked image that passed every check. Built only by :func:`redact` (SPEC §8.3)."""

    image: Image.Image = field(repr=False, compare=False)
    bill_id: str
    masked_sha256: str
    entry_sha256: str
    mask_count: int
    token: object = field(repr=False, compare=False, default=None)

    def __post_init__(self) -> None:
        if self.token is not _TOKEN:
            raise TypeError("RedactedImage can only be created by redaction.redact()")


def require_redacted(value: object) -> RedactedImage:
    """Guard for anything that would send an image: only a ``RedactedImage`` passes.

    Bytes, paths and plain Pillow images raise ``TypeError``; there is no other way in.
    """
    if not isinstance(value, RedactedImage):
        raise TypeError(f"expected a RedactedImage, got {type(value).__name__}")
    return value


def _pixel_hash(image: Image.Image) -> str:
    digest = hashlib.sha256()
    digest.update(f"{image.mode}|{image.width}x{image.height}|".encode("ascii"))
    digest.update(image.tobytes())
    return digest.hexdigest()


def _verify_masks(image: Image.Image, regions: list[Region]) -> None:
    """Every pixel of every region must be opaque black, or the image is refused."""
    for region in regions:
        x0, y0, x1, y1 = region.box
        extrema = image.crop((x0, y0, x1, y1)).getextrema()
        if extrema != ((0, 0), (0, 0), (0, 0)):
            raise RedactionError(f"mask verification failed for region {region.reason}")


def redact(
    original: Image.Image,
    original_sha256: str,
    bill_id: str | None,
    config: RedactionConfig,
) -> RedactedImage:
    """Mask a copy of ``original`` using its reviewed entry, or raise ``RedactionError``.

    Fails closed when: there is no entry; the entry is not reviewed; the hash or the
    dimensions differ; a box lies outside the image; or pixel verification fails. The
    original image object is never changed.
    """
    if not isinstance(original, Image.Image):
        raise TypeError(f"expected a Pillow image, got {type(original).__name__}")
    if not _SHA_RE.match(original_sha256):
        raise RedactionError("original_sha256 must be 64 lowercase hex digits")
    key, entry = config.find(original_sha256, bill_id)
    if not entry.reviewed:
        raise RedactionError(
            f"{key}: redaction entry is not reviewed, so the image will not be sent"
        )
    if original.size != (entry.width, entry.height):
        raise RedactionError(
            f"{key}: image is {original.width}x{original.height}, "
            f"entry says {entry.width}x{entry.height}"
        )
    for region in entry.regions:
        if region.box[2] > original.width or region.box[3] > original.height:
            raise RedactionError(f"{key}: a region lies outside the image")

    masked = original.convert("RGB")  # always a new image; the original is untouched
    draw = ImageDraw.Draw(masked)
    for region in entry.regions:  # exceptions are reviewed gaps and are never applied
        x0, y0, x1, y1 = region.box
        draw.rectangle((x0, y0, x1 - 1, y1 - 1), fill=_BLACK)
    _verify_masks(masked, list(entry.regions))
    return RedactedImage(
        image=masked,
        bill_id=key,
        masked_sha256=_pixel_hash(masked),
        entry_sha256=entry_sha256(entry),
        mask_count=len(entry.regions),
        token=_TOKEN,
    )


def write_preview(
    redacted: RedactedImage, name: str | None = None, directory: Path = MASKED_DIR
) -> Path:
    """Write a masked PNG preview for Ali to inspect; only masked pixels are ever written.

    The file lands in ``directory`` (``source/.masked/``, git-ignored) under a name made of
    letters, digits, ``_`` and ``-`` only, so it cannot escape that folder.
    """
    redacted = require_redacted(redacted)
    stem = name or redacted.bill_id
    if not _NAME_RE.match(stem):
        raise RedactionError("preview name may use letters, digits, '_' and '-' only")
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / f"{stem}.png"
    redacted.image.save(target, format="PNG")
    return target
