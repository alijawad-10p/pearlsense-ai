"""The single writer for runtime Gemini interaction records (SPEC §16.3).

One JSON line per attempt, appended to a local, git-ignored file. Records never
contain image bytes or API keys, and a record is written even when the attempt
raises. Later stages fill the fields; this module owns the format and the
guarantees.
"""

from __future__ import annotations

import json
import re
import time
import uuid
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from config import LLM_LOG_PATH

Kind = Literal[
    "extraction",
    "schema_repair",
    "provider_reextraction",
    "freeform",
    "poc",
    "evaluation",
    "cache_hit",
]
Outcome = Literal["ok", "transient_error", "validation_failed", "blocked", "model_error"]
CacheState = Literal["hit", "miss"]

MAX_ERROR_MESSAGE_CHARS = 500
_KEY_PATTERN = re.compile(r"AIza[0-9A-Za-z_\-]{35}")


def utc_now() -> str:
    """Return the current UTC time as an ISO-8601 string."""
    return datetime.now(UTC).isoformat(timespec="milliseconds")


@dataclass
class InteractionRecord:
    """One attempt, with the fields listed in SPEC §16.3."""

    kind: Kind
    bill_request_id: str
    bill_id: str = ""
    run_id: str = ""
    record_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    parent_record_id: str | None = None
    attempt: int = 1
    stage: str = ""
    timestamp_start: str = field(default_factory=utc_now)
    timestamp_end: str = ""
    latency_ms: int = 0
    model_requested: str = ""
    model_version_reported: str | None = None
    sdk_version: str = ""
    prompt_name: str = ""
    prompt_version: str = ""
    prompt_sha256: str = ""
    rendered_prompt: str = ""
    response_schema_sha256: str = ""
    generation_settings: dict[str, Any] = field(default_factory=dict)
    original_sha256: str = ""
    masked_sha256: str = ""
    redaction_entry_sha256: str = ""
    mask_count: int = 0
    cache_key: str = ""
    cache: CacheState = "miss"
    outcome: Outcome = "ok"
    error_class: str = ""
    http_status: int | None = None
    error_message: str = ""
    #: Sanitized 429 diagnostics (SPEC §16.3): quota IDs, metrics, dimensions, retry delay.
    quota_details: dict[str, Any] = field(default_factory=dict)
    finish_reason: str | None = None
    usage: dict[str, int] = field(default_factory=dict)
    raw_response_text: str | None = None
    validation_errors: list[dict[str, str]] = field(default_factory=list)
    git_commit: str = ""
    git_dirty: bool = False
    app_version: str = ""


def _scrub(value: Any, secrets: Sequence[str]) -> Any:
    """Replace secret values and API-key-shaped strings in every string, recursively."""
    if isinstance(value, str):
        for secret in secrets:
            if secret:
                value = value.replace(secret, "[REDACTED:secret]")
        return _KEY_PATTERN.sub("[REDACTED:secret]", value)
    if isinstance(value, dict):
        return {k: _scrub(v, secrets) for k, v in value.items()}
    if isinstance(value, list):
        return [_scrub(v, secrets) for v in value]
    return value


def scrub_text(text: str, secrets: Sequence[str] = ()) -> str:
    """``text`` with the exact secret values and any API-key-shaped strings replaced."""
    return str(_scrub(text, secrets))


class InteractionLog:
    """Append-only JSON-lines writer. ``secrets`` are exact values to keep out of records."""

    def __init__(self, path: Path = LLM_LOG_PATH, secrets: Sequence[str] = ()) -> None:
        self.path = path
        self._secrets = tuple(secrets)

    def write(self, record: InteractionRecord) -> None:
        """Append one record. Fills ``timestamp_end`` if unset and truncates the error message."""
        if not record.timestamp_end:
            record.timestamp_end = utc_now()
        record.error_message = record.error_message[:MAX_ERROR_MESSAGE_CHARS]
        data = _scrub(asdict(record), self._secrets)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(data, ensure_ascii=False) + "\n")

    @contextmanager
    def attempt(self, record: InteractionRecord) -> Iterator[InteractionRecord]:
        """Run one attempt and always write its record, including when it raises.

        If the body raises and the outcome is still ``ok``, the outcome becomes
        ``model_error`` and the exception class and message are recorded. The
        exception is re-raised.
        """
        started = time.monotonic()
        try:
            yield record
        except BaseException as exc:
            if record.outcome == "ok":
                record.outcome = "model_error"
            record.error_class = record.error_class or type(exc).__name__
            record.error_message = record.error_message or str(exc)
            raise
        finally:
            record.latency_ms = int((time.monotonic() - started) * 1000)
            self.write(record)
