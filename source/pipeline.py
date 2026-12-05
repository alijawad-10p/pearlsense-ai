"""The shared bill pipeline for the batch command and the UI (SPEC §5.1, §13.2, §13.4).

``process_bill`` decodes the image, passes it through the redaction gate (only an approved
``RedactedImage`` can reach the extractor), extracts and strictly validates, applies the provider
rule, normalizes, runs the arithmetic checks and projects Level 1 from the validated bill.
``process_folder`` runs it for each bill in turn and turns per-bill failures into failed results,
so no bill stops the others. The interaction log holds the only model records; an unexpected
per-bill exception also leaves a stack trace (never its message) in the local error log.
"""

from __future__ import annotations

import time
import traceback
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

import errors
import imaging
import redaction
from answers import answer_all, unreadable_answers
from checks import CheckResult, expected_provider, run_checks
from config import (
    ERROR_LOG_PATH,
    ExtractionError,
    ImageError,
    ModelError,
    RedactionError,
    TemplateError,
)
from extractor import Extraction, Extractor
from level1 import failed_bill, project
from normalize import normalize
from redaction import RedactionConfig
from schemas import ExtractedBill, Level1Bill, NormalizedBill, Provider

BillStatus = Literal["ok", "provider_mismatch", "failed"]
ProviderStatus = Literal["matched", "provider_mismatch", "not_cross_checked"]


@dataclass(frozen=True)
class RedactionSummary:
    """What was masked, as a hash and a count (never coordinates or pixels)."""

    entry_sha256: str
    mask_count: int


@dataclass(frozen=True)
class BillResult:
    """One bill's outcome. A failed bill has no extraction, and Level 1 has nulls (SPEC §13.4)."""

    bill_id: str
    status: BillStatus
    level1: Level1Bill = field(repr=False)
    provider_status: ProviderStatus | None = None
    extracted: ExtractedBill | None = field(default=None, repr=False)
    normalized: NormalizedBill | None = field(default=None, repr=False)
    checks: list[CheckResult] = field(default_factory=list, repr=False)
    redaction: RedactionSummary | None = None
    answers: dict[str, str] = field(default_factory=dict, repr=False)
    bill_request_id: str = ""
    cache_hit: bool = False
    repaired: bool = False
    reextracted: bool = False
    error: str = ""
    error_kind: str = ""  # the errors.py kind of a failed model call, "" otherwise


STOP_KINDS = ("daily_quota", "auth")  # failures no later bill can get past


def failed_result(
    bill_id: str, error: str, bill_request_id: str = "", error_kind: str = ""
) -> BillResult:
    """Result for a bill that could not be read: 18 null Level 1 keys, provider from the name."""
    return BillResult(
        bill_id, "failed", failed_bill(expected_provider(bill_id)),
        answers=unreadable_answers(), bill_request_id=bill_request_id, error=error,
        error_kind=error_kind,
    )  # fmt: skip


def _apply_provider_rule(
    expected: Provider | None, first: Extraction, reextract: Callable[[], Extraction]
) -> tuple[Extraction, ProviderStatus, bool]:
    """SPEC §13.2. Returns the extraction to use, the provider status and whether it re-ran."""
    if expected is None:
        return first, "not_cross_checked", False
    if first.bill.provider == expected:
        return first, "matched", False
    try:
        second = reextract()
    except (ModelError, ExtractionError):
        # The first extraction is valid: keep it, flagged, instead of failing the bill (§13.2).
        return first, "provider_mismatch", True
    status: ProviderStatus = "matched" if second.bill.provider == expected else "provider_mismatch"
    return second, status, True


def process_bill(
    source: Path,
    bill_id: str,
    *,
    extractor: Extractor,
    config: RedactionConfig,
    run_id: str = "",
    use_cache: bool = True,
) -> BillResult:
    """Process one image file. Raises ``ImageError``, ``RedactionError``, ``ModelError`` or
    ``ExtractionError``; a failed redaction gate means no request is made.
    """
    image, original_sha256 = imaging.load_image(source)
    redacted = redaction.redact(image, original_sha256, bill_id, config)
    summary = RedactionSummary(redacted.entry_sha256, redacted.mask_count)
    request_id = str(uuid.uuid4())

    def run(kind: Literal["extraction", "provider_reextraction"], parent: str | None) -> Extraction:
        return extractor.extract(
            redacted, original_sha256, bill_request_id=request_id, run_id=run_id,
            use_cache=use_cache and kind == "extraction", kind=kind, parent_record_id=parent,
        )  # fmt: skip

    first = run("extraction", None)
    expected = expected_provider(bill_id)
    used, provider_status, reextracted = _apply_provider_rule(
        expected, first, lambda: run("provider_reextraction", first.record_id)
    )
    bill = used.bill
    normalized = normalize(bill)
    checks = run_checks(bill, normalized)
    mismatch = provider_status == "provider_mismatch"
    retry_failed = mismatch and reextracted and used is first
    return BillResult(
        bill_id=bill_id,
        status="provider_mismatch" if mismatch else "ok",
        level1=project(bill, expected or bill.provider),
        provider_status=provider_status,
        extracted=bill,
        normalized=normalized,
        checks=checks,
        redaction=summary,
        answers=answer_all(bill, normalized),
        bill_request_id=request_id,
        cache_hit=used.cache_hit,
        repaired=used.repaired,
        reextracted=reextracted,
        error="the provider re-extraction failed, so the first extraction was kept"
        if retry_failed
        else "",
    )


def _find_images(folder: Path, bill_ids: Sequence[str] | None) -> list[tuple[str, Path]]:
    try:
        images = {p.stem: p for p in imaging.list_images(folder)}
    except ImageError:
        raise TemplateError(f"bills folder not found or not readable: {folder.name}") from None
    wanted = list(bill_ids) if bill_ids is not None else sorted(images)
    missing = [b for b in wanted if b not in images]
    if missing:
        raise TemplateError(f"no image for bill(s): {', '.join(missing)}")
    return [(b, images[b]) for b in wanted]


def record_error(path: Path, run_id: str, bill_id: str, exc: BaseException) -> None:
    """Append a stack trace to the local error log. The exception message is withheld because it
    could quote bill content; the frames and the exception type are kept. Never raises.
    """
    frames = "".join(traceback.format_tb(exc.__traceback__))
    entry = (
        f"{datetime.now(UTC).isoformat(timespec='seconds')} run {run_id} bill {bill_id}\n"
        f"{frames}{type(exc).__name__}: <message withheld>\n\n"
    )
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(entry)
    except OSError:
        pass


def process_folder(
    folder: Path,
    *,
    extractor: Extractor,
    config: RedactionConfig,
    bill_ids: Sequence[str] | None = None,
    run_id: str | None = None,
    use_cache: bool = True,
    pace_seconds: float = 0.0,
    error_log: Path = ERROR_LOG_PATH,
    progress: Callable[[int, int, BillResult], None] | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> list[BillResult]:
    """Process bills one after another (``bill_ids`` or every image in ``folder``).

    A missing folder or image raises ``TemplateError`` before any work. A per-bill
    ``ImageError``, ``RedactionError``, ``ModelError`` or ``ExtractionError`` becomes a failed
    result with an explanatory message and the run continues. Any other exception is recorded
    (stack trace, no message) in ``error_log`` and also becomes a failed result; only
    ``KeyboardInterrupt`` and the like propagate.
    """
    targets = _find_images(folder, bill_ids)
    run = run_id or str(uuid.uuid4())
    results: list[BillResult] = []
    for number, (bill_id, path) in enumerate(targets, start=1):
        if number > 1 and pace_seconds > 0:
            sleep(pace_seconds)
        try:
            result = process_bill(
                path, bill_id, extractor=extractor, config=config, run_id=run, use_cache=use_cache
            )
        except (ImageError, RedactionError, ModelError, ExtractionError) as exc:
            kind = errors.classify(exc) if isinstance(exc, ModelError | ExtractionError) else ""
            result = failed_result(bill_id, str(exc), error_kind=kind)
        except Exception as exc:  # a bug in one bill must not abort the batch (§13.4)
            record_error(error_log, run, bill_id, exc)
            result = failed_result(
                bill_id, f"unexpected {type(exc).__name__}; the stack trace is in the local log"
            )
        results.append(result)
        if progress is not None:
            progress(number, len(targets), result)
        if result.error_kind in STOP_KINDS:
            # Today's limit (or the key) is gone: the other bills would fail the same way.
            for later, (later_id, _path) in enumerate(targets[number:], start=number + 1):
                skipped = failed_result(
                    later_id, "not attempted: an earlier bill stopped the run",
                    error_kind=result.error_kind,
                )  # fmt: skip
                results.append(skipped)
                if progress is not None:
                    progress(later, len(targets), skipped)
            break
    return results
