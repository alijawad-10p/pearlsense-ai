"""Redaction gate: mask registry, proposals, approval, fail-closed checks (SPEC §3, §8).

No image may reach a model API unless it passes through :func:`redact`, which needs an
*approved* redaction entry (``reviewed: true``) whose region set matches the hash recorded
at approval. Local detection (``pii_detect``) only *proposes* regions; a person approves the
masked preview. Nothing here approves automatically, and there is no bypass, flag or
override. Every problem raises ``RedactionError`` and the caller makes no API call.

The registry holds coordinates and hashes only, never image content or recognized text.
Coordinates are integer pixels of the original after EXIF orientation and before resizing,
as half-open boxes ``[x0, y0, x1, y1)``; the caller passes the already-oriented image.
Originals are never written.
"""

from __future__ import annotations

import argparse
import builtins
import hashlib
import json
import os
import re
import sys
import tempfile
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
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

import pii_detect
from config import (
    MASKED_DIR,
    REDACTION_CONFIG_PATH,
    ImageError,
    PearlSenseError,
    RedactionError,
)
from imaging import list_images, load_image

#: Reviewer of persisted entries (SPEC §3 item 7, decision R5): the project owner.
APPROVER = "Ali"
#: Label of an in-memory, upload-session approval (R1, R5). It is never written to the registry.
SESSION_REVIEWER = "session user"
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
    "person_name",
    "address",
    "phone",
    "national_id",
    "email",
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
    "person_name",
    "address",
    "phone",
    "national_id",
    "email",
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


def hash_region_pairs(
    regions: Iterable[tuple[Sequence[object], object]],
    exceptions: Iterable[tuple[Sequence[object], object]] = (),
) -> str:
    """Order-independent SHA-256 of a region set: every (box, reason) of regions and exceptions.

    This is the hash recorded at approval (R7). It covers exceptions too, because they are part
    of what the reviewer saw and signed off.
    """

    def canon(pairs: Iterable[tuple[Sequence[object], object]]) -> list[list[object]]:
        rows = [[*box, reason] for box, reason in pairs]
        return sorted(rows, key=lambda row: json.dumps(row))

    payload = json.dumps(
        {"regions": canon(regions), "exceptions": canon(exceptions)},
        separators=(",", ":"),
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("ascii")).hexdigest()


def region_set_sha256(
    regions: Sequence[Region | ExceptionRegion], exceptions: Sequence[ExceptionRegion]
) -> str:
    """The region-set hash of validated regions and exceptions (see ``hash_region_pairs``)."""
    return hash_region_pairs(
        [(r.box, r.reason) for r in regions], [(e.box, e.reason) for e in exceptions]
    )


class Entry(_Strict):
    """The review record for one image. New entries are ``reviewed: false`` (SPEC §8.1)."""

    original_sha256: Sha256
    width: Annotated[int, Field(gt=0)]
    height: Annotated[int, Field(gt=0)]
    reviewed: bool
    reviewed_by: str | None = None
    reviewed_on: str | None = None
    reviewed_regions_sha256: Sha256 | None = None
    regions: list[Region]
    exceptions: list[ExceptionRegion] = Field(default_factory=list)

    @model_validator(mode="after")
    def _approval_is_consistent(self) -> Self:
        if not self.reviewed:
            if (
                self.reviewed_by is not None
                or self.reviewed_on is not None
                or self.reviewed_regions_sha256 is not None
            ):
                raise ValueError("an unreviewed entry must not carry approval details")
            return self
        if self.reviewed_by not in (APPROVER, SESSION_REVIEWER):
            raise ValueError(f"a reviewed entry needs reviewed_by == {APPROVER!r}")
        try:
            when = date.fromisoformat(self.reviewed_on or "")
        except ValueError as exc:
            raise ValueError("a reviewed entry needs reviewed_on as YYYY-MM-DD") from exc
        if when > date.today():
            raise ValueError("reviewed_on must not be in the future")
        if self.reviewed_regions_sha256 != region_set_sha256(self.regions, self.exceptions):
            raise ValueError("regions changed after approval, or the approval hash is missing")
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

    def get(self, original_sha256: str, bill_id: str | None = None) -> tuple[str, Entry] | None:
        """Return ``(bill_id, entry)`` for an image, or None when it has no entry.

        A ``bill_id`` that has an entry must match the image's hash: a different file under a
        known name raises and never falls back to another entry. Without a known ``bill_id``
        the hash decides.
        """
        if bill_id is not None and bill_id in self.root:
            entry = self.root[bill_id]
            if entry.original_sha256 != original_sha256:
                raise RedactionError(f"{bill_id}: image hash does not match its redaction entry")
            return bill_id, entry
        for key, entry in self.root.items():
            if entry.original_sha256 == original_sha256:
                return key, entry
        return None

    def find(self, original_sha256: str, bill_id: str | None = None) -> tuple[str, Entry]:
        """Like ``get`` but a missing entry raises ``RedactionError`` (fail closed)."""
        found = self.get(original_sha256, bill_id)
        if found is None:
            raise RedactionError(
                f"{bill_id or 'image'}: no redaction entry, so the image will not be sent"
            )
        return found

    def counts(self) -> tuple[int, int]:
        """``(reviewed, pending)`` entry counts, for status displays."""
        reviewed = sum(1 for entry in self.root.values() if entry.reviewed)
        return reviewed, len(self.root) - reviewed


def parse_config(text: str) -> RedactionConfig:
    """Validate registry JSON text. Any problem raises ``RedactionError`` (fail closed)."""
    try:
        config = RedactionConfig.model_validate_json(text)
    except ValidationError as exc:
        details = "; ".join(
            f"{'.'.join(str(part) for part in err['loc'])}: {err['msg']}" for err in exc.errors()
        )
        raise RedactionError(f"invalid redaction configuration: {details}") from exc
    _require_persistable(config)
    return config


def _require_persistable(config: RedactionConfig) -> None:
    """Persisted entries are approved by the owner; a session approval never belongs in the file."""
    for key, entry in config.entries.items():
        if entry.reviewed and entry.reviewed_by != APPROVER:
            raise RedactionError(
                f"{key}: only {APPROVER}'s approvals can be stored in the registry"
            )


def save_config(config: RedactionConfig, path: Path = REDACTION_CONFIG_PATH) -> None:
    """Write the registry atomically. Refuses session approvals; never writes recognized text."""
    _require_persistable(config)
    body = json.dumps(
        {key: config.entries[key].model_dump(mode="json") for key in sorted(config.entries)},
        indent=2,
        ensure_ascii=True,
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".redaction-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(body + "\n")
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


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


def _check_geometry(original: Image.Image, entry: Entry, key: str) -> None:
    if original.size != (entry.width, entry.height):
        raise RedactionError(
            f"{key}: image is {original.width}x{original.height}, "
            f"entry says {entry.width}x{entry.height}"
        )
    for region in entry.regions:
        if region.box[2] > original.width or region.box[3] > original.height:
            raise RedactionError(f"{key}: a region lies outside the image")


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
    if entry.reviewed_regions_sha256 != region_set_sha256(entry.regions, entry.exceptions):
        raise RedactionError(
            f"{key}: regions changed after approval, so the image will not be sent"
        )
    _check_geometry(original, entry, key)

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


@dataclass(frozen=True)
class PreviewImage:
    """A masked preview of a proposed or approved entry, for a person to look at.

    Deliberately NOT a ``RedactedImage``: ``require_redacted`` rejects it, so it can never be
    sent. ``regions_sha256`` identifies exactly the region set that was masked, and approval
    must present it (``approve``).
    """

    image: Image.Image = field(repr=False, compare=False)
    bill_id: str
    regions_sha256: str
    mask_count: int
    grid: bool


def _draw_grid(image: Image.Image, step: int = 100) -> None:
    """Overlay a labelled coordinate grid (preview copies only) to read off missed boxes."""
    draw = ImageDraw.Draw(image)
    colour = (255, 0, 255)
    for x in range(0, image.width, step):
        draw.line((x, 0, x, image.height), fill=colour, width=1)
        draw.text((x + 2, 2), str(x), fill=colour)
    for y in range(step, image.height, step):
        draw.line((0, y, image.width, y), fill=colour, width=1)
        draw.text((2, y + 2), str(y), fill=colour)


def preview(
    original: Image.Image,
    original_sha256: str,
    bill_id: str,
    entry: Entry,
    *,
    grid: bool = False,
) -> PreviewImage:
    """Mask a copy of ``original`` with the entry's regions, whatever its review status.

    The hash and dimensions must match the entry, as for ``redact``. The original is not
    changed. The result can be viewed or written to ``source/.masked/`` but never sent.
    """
    if not isinstance(original, Image.Image):
        raise TypeError(f"expected a Pillow image, got {type(original).__name__}")
    if entry.original_sha256 != original_sha256:
        raise RedactionError(f"{bill_id}: image hash does not match its redaction entry")
    _check_geometry(original, entry, bill_id)
    masked = original.convert("RGB")
    draw = ImageDraw.Draw(masked)
    for region in entry.regions:
        x0, y0, x1, y1 = region.box
        draw.rectangle((x0, y0, x1 - 1, y1 - 1), fill=_BLACK)
    _verify_masks(masked, list(entry.regions))  # before the grid, which draws over pixels
    if grid:
        _draw_grid(masked)
    return PreviewImage(
        image=masked,
        bill_id=bill_id,
        regions_sha256=region_set_sha256(entry.regions, entry.exceptions),
        mask_count=len(entry.regions),
        grid=grid,
    )


def write_preview(
    shown: RedactedImage | PreviewImage, name: str | None = None, directory: Path = MASKED_DIR
) -> Path:
    """Write a masked PNG for a person to inspect; only masked pixels are ever written.

    The file lands in ``directory`` (``source/.masked/``, git-ignored) under a name made of
    letters, digits, ``_`` and ``-`` only, so it cannot escape that folder.
    """
    if not isinstance(shown, RedactedImage | PreviewImage):
        raise TypeError(f"expected a RedactedImage or PreviewImage, got {type(shown).__name__}")
    stem = name or shown.bill_id
    if not _NAME_RE.match(stem):
        raise RedactionError("preview name may use letters, digits, '_' and '-' only")
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / f"{stem}.png"
    shown.image.save(target, format="PNG")
    return target


# ------------------------------------------------- proposals, corrections, approval


def regions_from_candidates(candidates: Iterable[pii_detect.Candidate]) -> list[Region]:
    """Turn detector candidates into validated regions (a reason outside §8.1 is an error)."""
    try:
        return [Region(box=c.box, reason=c.reason) for c in candidates]  # type: ignore[arg-type]
    except ValidationError as exc:
        raise RedactionError("detector produced an invalid region") from exc


def _union(existing: Sequence[Region], new: Sequence[Region]) -> list[Region]:
    """Existing regions first, then new ones that are not already present (idempotent)."""
    merged = list(existing)
    seen = {(r.box, r.reason) for r in merged}
    for region in new:
        if (region.box, region.reason) not in seen:
            seen.add((region.box, region.reason))
            merged.append(region)
    return merged


def _unreviewed(entry: Entry, regions: Sequence[Region]) -> Entry:
    """A copy of ``entry`` with new regions and no approval."""
    return Entry(
        original_sha256=entry.original_sha256,
        width=entry.width,
        height=entry.height,
        reviewed=False,
        regions=list(regions),
        exceptions=list(entry.exceptions),
    )


def reuse(entry: Entry) -> Entry:
    """An approved entry's regions as an unreviewed entry: a fresh approval is still needed."""
    if not entry.reviewed:
        raise RedactionError("only an approved entry can be reused")
    return _unreviewed(entry, entry.regions)


def propose(original: Image.Image, original_sha256: str, existing: Entry | None = None) -> Entry:
    """Run local detection and return an unreviewed entry holding the proposed regions.

    Proposed regions are added to any the entry already has, so earlier corrections are kept.
    An approved entry is never touched. Detection failure raises ``RedactionError`` and no
    entry is produced.
    """
    if not _SHA_RE.match(original_sha256):
        raise RedactionError("original_sha256 must be 64 lowercase hex digits")
    if existing is not None:
        if existing.reviewed:
            raise RedactionError("entry is already approved; correct it to change its regions")
        if existing.original_sha256 != original_sha256:
            raise RedactionError("image hash does not match its redaction entry")
    found = regions_from_candidates(pii_detect.detect_image(original))
    base = existing or Entry(
        original_sha256=original_sha256,
        width=original.width,
        height=original.height,
        reviewed=False,
        regions=[],
    )
    return _unreviewed(base, _union(base.regions, found))


def correct(entry: Entry, *, add: Sequence[Region] = (), remove: Sequence[int] = ()) -> Entry:
    """Add regions and/or remove regions by index. The result is unreviewed (approval withdrawn)."""
    bad = [i for i in remove if not 0 <= i < len(entry.regions)]
    if bad:
        raise RedactionError(f"no region at index {bad[0]}")
    kept = [r for i, r in enumerate(entry.regions) if i not in set(remove)]
    return _unreviewed(entry, _union(kept, list(add)))


def _approved(entry: Entry, shown: PreviewImage, reviewer: str, when: date) -> Entry:
    if not isinstance(shown, PreviewImage):
        raise TypeError(
            f"approval needs the PreviewImage that was shown, got {type(shown).__name__}"
        )
    if entry.reviewed:
        raise RedactionError("entry is already approved")
    digest = region_set_sha256(entry.regions, entry.exceptions)
    if shown.regions_sha256 != digest:
        raise RedactionError("the preview shown does not match these regions; nothing approved")
    return Entry(
        original_sha256=entry.original_sha256,
        width=entry.width,
        height=entry.height,
        reviewed=True,
        reviewed_by=reviewer,
        reviewed_on=when.isoformat(),
        reviewed_regions_sha256=digest,
        regions=list(entry.regions),
        exceptions=list(entry.exceptions),
    )


def approve(entry: Entry, shown: PreviewImage, *, reviewed_on: date | None = None) -> Entry:
    """Approve an entry as the owner, given the preview of exactly its regions.

    There is no automatic path: the caller must hold the ``PreviewImage`` that was shown, and
    its region-set hash must equal the entry's. The result is the owner-approved entry that
    the registry may store.
    """
    return _approved(entry, shown, APPROVER, reviewed_on or date.today())


def approve_session(entry: Entry, shown: PreviewImage) -> Entry:
    """Approve an upload for this session only (R1, R5): labelled ``session user``.

    The result works with ``redact`` through an in-memory ``RedactionConfig`` but
    ``save_config`` refuses it, so it is never persisted.
    """
    return _approved(entry, shown, SESSION_REVIEWER, date.today())


# --------------------------------------------------------------------------- CLI


def _summary(regions: Iterable[Region]) -> str:
    counts = Counter(r.reason for r in regions)
    return ", ".join(f"{reason} {n}" for reason, n in sorted(counts.items())) or "none"


def _bill_id(path: Path) -> str:
    if not _NAME_RE.match(path.stem):
        raise RedactionError(f"{path.name}: file name cannot be used as a bill id")
    return path.stem


def _load_registry(path: Path) -> RedactionConfig:
    """The registry file, or an empty one when it does not exist yet. Invalid files raise."""
    if not path.exists():
        return RedactionConfig.model_validate({})
    return load_config(path)


def _with_entries(config: RedactionConfig, updates: dict[str, Entry]) -> RedactionConfig:
    return RedactionConfig.model_validate({**config.entries, **updates})


def _confirm(bill_id: str, regions: int, digest: str, input_fn: Callable[[str], str]) -> None:
    """The owner types the bill id to approve. No flag can answer this; no terminal means no."""
    if input_fn is builtins.input and not sys.stdin.isatty():
        raise RedactionError("approval needs an interactive terminal")
    prompt = (
        f"Approve exactly these {regions} masked regions (region hash {digest[:12]}) "
        f"for {bill_id}? Type the bill id to confirm: "
    )
    try:
        answer = input_fn(prompt)
    except EOFError as exc:
        raise RedactionError("approval cancelled: no answer given") from exc
    if answer.strip() != bill_id:
        raise RedactionError("approval cancelled: the bill id did not match")


def _run_images(folder: Path, action: Callable[[Path], None]) -> int:
    """Apply ``action`` to every image; report errors per image and return the error count."""
    failures = 0
    for path in list_images(folder):
        try:
            action(path)
        except PearlSenseError as exc:
            failures += 1
            print(f"{path.name}: ERROR {exc}", file=sys.stderr)
    return failures


def main(
    argv: Sequence[str] | None = None,
    *,
    config_path: Path = REDACTION_CONFIG_PATH,
    masked_dir: Path = MASKED_DIR,
    input_fn: Callable[[str], str] = input,
) -> int:
    """Command line for the redaction workflow. Returns the exit code (0 ok, 1 any error).

    ``--init``, ``--detect``, ``--preview`` and ``--approve``; see SPEC §8.3. Output holds
    counts and reasons only, never recognized text. There is deliberately no ``--yes`` flag.
    """
    parser = argparse.ArgumentParser(prog="redaction.py", description=main.__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--init", metavar="DIR", type=Path, help="add skeleton entries")
    action.add_argument("--detect", metavar="DIR", type=Path, help="propose regions locally")
    action.add_argument("--preview", action="store_true", help="write masked previews")
    action.add_argument("--approve", metavar="BILL_ID", help="approve one image's preview")
    parser.add_argument("--bills", type=Path, help="folder of images (preview and approve)")
    parser.add_argument("--grid", action="store_true", help="overlay a coordinate grid")
    args = parser.parse_args(argv)
    if (args.preview or args.approve) and args.bills is None:
        parser.error("--preview and --approve need --bills DIR")
    if args.grid and not args.preview:
        parser.error("--grid goes with --preview")

    try:
        config = _load_registry(config_path)
    except PearlSenseError as exc:
        print(f"ERROR {exc}", file=sys.stderr)
        return 1
    updates: dict[str, Entry] = {}

    def entry_for(path: Path) -> tuple[Image.Image, str, str, tuple[str, Entry] | None]:
        image, digest = load_image(path)
        bill_id = _bill_id(path)
        return image, digest, bill_id, config.get(digest, bill_id)

    def init_one(path: Path) -> None:
        image, digest, bill_id, found = entry_for(path)
        if found is not None:
            print(f"{bill_id}: entry exists, left unchanged")
            return
        updates[bill_id] = Entry(
            original_sha256=digest, width=image.width, height=image.height, reviewed=False,
            regions=[],
        )  # fmt: skip
        print(f"{bill_id}: skeleton entry added (not reviewed, no regions)")

    def detect_one(path: Path) -> None:
        image, digest, bill_id, found = entry_for(path)
        key, existing = found if found else (bill_id, None)
        if existing is not None and existing.reviewed:
            print(f"{key}: already approved, not changed")
            return
        entry = propose(image, digest, existing)
        updates[key] = entry
        print(f"{key}: {len(entry.regions)} proposed ({_summary(entry.regions)}); not reviewed")

    def preview_one(path: Path) -> None:
        image, digest, bill_id, found = entry_for(path)
        if found is None:
            print(f"{bill_id}: no entry, no preview")
            return
        key, entry = found
        shown = preview(image, digest, key, entry, grid=args.grid)
        target = write_preview(shown, key, masked_dir)
        status = "approved" if entry.reviewed else "pending"
        regions = f"{shown.mask_count} regions ({_summary(entry.regions)})"
        print(f"{key}: {regions}; {status}; {target.name}")

    failures = 0
    if args.init is not None:
        failures = _run_images(args.init, init_one)
    elif args.detect is not None:
        failures = _run_images(args.detect, detect_one)
    elif args.preview:
        failures = _run_images(args.bills, preview_one)
    else:
        failures = _approve(args.approve, args.bills, config, updates, masked_dir, input_fn)

    if updates:
        try:
            save_config(_with_entries(config, updates), config_path)
        except (PearlSenseError, ValidationError, OSError) as exc:
            print(f"ERROR registry not saved: {exc}", file=sys.stderr)
            return 1
    return 1 if failures else 0


def _approve(
    bill_id: str,
    folder: Path,
    config: RedactionConfig,
    updates: dict[str, Entry],
    masked_dir: Path,
    input_fn: Callable[[str], str],
) -> int:
    """Show the preview of one image and approve it only after the owner types its id."""
    try:
        matches = [p for p in list_images(folder) if p.stem == bill_id]
        if len(matches) != 1:
            raise RedactionError(f"{bill_id}: expected exactly one image, found {len(matches)}")
        image, digest = load_image(matches[0])
        found = config.get(digest, bill_id)
        if found is None:
            raise RedactionError(f"{bill_id}: no entry; run --init or --detect first")
        key, entry = found
        shown = preview(image, digest, key, entry)
        target = write_preview(shown, key, masked_dir)
        print(
            f"{key}: {shown.mask_count} regions ({_summary(entry.regions)}); preview {target.name}"
        )
        _confirm(key, shown.mask_count, shown.regions_sha256, input_fn)
        updates[key] = approve(entry, shown)
        print(f"{key}: approved")
    except (PearlSenseError, ImageError) as exc:
        print(f"{bill_id}: ERROR {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
