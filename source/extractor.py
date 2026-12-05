"""Gemini extraction with cache, bounded retries and one schema repair (SPEC §9.5 to §9.7, §13.1).

``Extractor.extract`` turns one approved ``RedactedImage`` into a strictly validated
``ExtractedBill``:

1. a cache hit is re-validated and logged as a ``cache_hit`` record, with no request;
2. otherwise one request, retried on transient errors only (up to two more attempts, with
   exponential backoff);
3. an invalid response gets at most one schema-repair request, built from the extraction prompt,
   the previous response and a sanitized error list (field path and error type only);
4. a second invalid response raises ``ExtractionError``.

Only a ``RedactedImage`` reaches ``GeminiClient``. Every attempt is logged by the client or here
(``validation_failed`` and ``cache_hit``); nothing here logs image bytes, OCR text or bill values.
"""

from __future__ import annotations

import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from cache import CACHE_DIR, CacheEntry, read_entry, write_entry
from config import SOURCE_DIR, ConfigError, ExtractionError, ModelError, Settings
from gemini_client import GeminiClient, GenerationResult, Prompt, TransientModelError, load_prompt
from interaction_log import InteractionLog, InteractionRecord, Kind
from redaction import RedactedImage, require_redacted
from schemas import ExtractedBill, gemini_response_schema

PROMPTS_DIR = SOURCE_DIR / "prompts"
#: Fallback delays before the second and third attempt of one request (SPEC §9.6: up to 2 more).
BACKOFF_SECONDS: tuple[float, ...] = (2.0, 4.0)


def validation_errors(exc: ValidationError) -> list[dict[str, str]]:
    """Field path and error type only; never the offending input (SPEC §9.4)."""
    return [
        {"path": ".".join(str(part) for part in err["loc"]), "type": err["type"]}
        for err in exc.errors(include_input=False, include_url=False, include_context=False)
    ]


def render_repair_prompt(
    extraction: Prompt, repair: Prompt, previous: str, errors: list[dict[str, str]]
) -> Prompt:
    """The repair request text (SPEC §9.4), recorded under the repair prompt's name and hash."""
    listed = "\n".join(f"- {e['path']}: {e['type']}" for e in errors)
    text = (
        f"{extraction.text}\n\n---\n\n{repair.text}\n\n"
        f"## Previous response\n\n{previous}\n\n## Validation errors\n\n{listed}"
    )
    return Prompt(repair.name, repair.version, repair.sha256, text)


@dataclass(frozen=True)
class Extraction:
    """A validated bill and how it was obtained.

    For a cache hit, ``record_id`` is the new ``cache_hit`` record and ``source_record_id`` is
    the original interaction record that produced the cached response (empty for a fresh one).
    """

    bill: ExtractedBill
    bill_request_id: str
    record_id: str
    cache_hit: bool
    repaired: bool
    source_record_id: str = ""


class Extractor:
    """Runs the extraction flow for one image at a time."""

    def __init__(
        self,
        client: GeminiClient,
        log: InteractionLog,
        extraction_prompt: Prompt,
        repair_prompt: Prompt,
        *,
        schema: dict[str, Any] | None = None,
        cache_dir: Path = CACHE_DIR,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._client = client
        self._log = log
        self._extraction = extraction_prompt
        self._repair = repair_prompt
        self._schema = schema if schema is not None else gemini_response_schema()
        self._cache_dir = cache_dir
        self._sleep = sleep

    def extract(
        self,
        image: RedactedImage,
        original_sha256: str,
        *,
        bill_request_id: str | None = None,
        run_id: str = "",
        use_cache: bool = True,
        kind: Kind = "extraction",
        parent_record_id: str | None = None,
    ) -> Extraction:
        """Extract and strictly validate one bill. Raises ``ModelError`` or ``ExtractionError``."""
        redacted = require_redacted(image)
        request_id = bill_request_id or str(uuid.uuid4())
        key = self._client.request_key(redacted, self._extraction, self._schema, original_sha256)

        if use_cache and (hit := self._from_cache(redacted, key, request_id, run_id)):
            return hit

        first = self._request(
            redacted, self._extraction, original_sha256, kind, request_id, run_id, parent_record_id
        )
        try:
            bill = ExtractedBill.model_validate_json(first.text)
        except ValidationError as exc:
            errors = validation_errors(exc)
            self._log_invalid(redacted, first, kind, request_id, errors)
            return self._repaired(redacted, original_sha256, key, first, errors, request_id, run_id)
        write_entry(CacheEntry(key, first.record_id, first.text), self._cache_dir)
        return Extraction(bill, request_id, first.record_id, cache_hit=False, repaired=False)

    def _repaired(
        self,
        redacted: RedactedImage,
        original_sha256: str,
        key: str,
        first: GenerationResult,
        errors: list[dict[str, str]],
        request_id: str,
        run_id: str,
    ) -> Extraction:
        prompt = render_repair_prompt(self._extraction, self._repair, first.text, errors)
        second = self._request(
            redacted, prompt, original_sha256, "schema_repair", request_id, run_id, first.record_id
        )
        try:
            bill = ExtractedBill.model_validate_json(second.text)
        except ValidationError as exc:
            remaining = validation_errors(exc)
            self._log_invalid(redacted, second, "schema_repair", request_id, remaining)
            raise ExtractionError(
                f"{redacted.bill_id}: the response is still invalid after one repair "
                f"request ({len(remaining)} error(s))"
            ) from None
        write_entry(CacheEntry(key, second.record_id, second.text), self._cache_dir)
        return Extraction(bill, request_id, second.record_id, cache_hit=False, repaired=True)

    def _request(
        self,
        redacted: RedactedImage,
        prompt: Prompt,
        original_sha256: str,
        kind: Kind,
        request_id: str,
        run_id: str,
        parent_record_id: str | None,
    ) -> GenerationResult:
        """One logical request: up to 1 + len(BACKOFF_SECONDS) attempts, transient errors only."""
        parent = parent_record_id
        for attempt in range(1, len(BACKOFF_SECONDS) + 2):
            try:
                return self._client.generate(
                    redacted, prompt, self._schema, kind=kind, bill_request_id=request_id,
                    run_id=run_id, parent_record_id=parent, attempt=attempt,
                    original_sha256=original_sha256,
                )  # fmt: skip
            except TransientModelError as exc:
                if attempt > len(BACKOFF_SECONDS):
                    final = ModelError(f"{exc} (gave up after {attempt} attempts)")
                    final.kind, final.note = exc.kind, exc.note
                    final.retry_after, final.record_id = exc.retry_after, exc.record_id
                    raise final from None
                parent = exc.record_id or parent
                delay = (
                    exc.retry_after if exc.retry_after is not None else BACKOFF_SECONDS[attempt - 1]
                )
                self._sleep(delay)
        raise AssertionError("unreachable")  # pragma: no cover

    def _from_cache(
        self, redacted: RedactedImage, key: str, request_id: str, run_id: str
    ) -> Extraction | None:
        entry = read_entry(key, self._cache_dir)
        if entry is None:
            return None
        try:
            bill = ExtractedBill.model_validate_json(entry.text)
        except ValidationError:
            return None  # a stale or damaged entry is a miss
        record = InteractionRecord(
            kind="cache_hit", bill_request_id=request_id, bill_id=redacted.bill_id,
            run_id=run_id, parent_record_id=entry.record_id,
            model_requested=self._client.model_name, masked_sha256=redacted.masked_sha256,
            redaction_entry_sha256=redacted.entry_sha256, mask_count=redacted.mask_count,
            cache_key=key, cache="hit",
        )  # fmt: skip
        self._log.write(record)
        return Extraction(
            bill, request_id, record.record_id, cache_hit=True, repaired=False,
            source_record_id=entry.record_id,
        )  # fmt: skip

    def _log_invalid(
        self,
        redacted: RedactedImage,
        result: GenerationResult,
        kind: Kind,
        request_id: str,
        errors: list[dict[str, str]],
    ) -> None:
        self._log.write(
            InteractionRecord(
                kind=kind, bill_request_id=request_id, bill_id=redacted.bill_id,
                parent_record_id=result.record_id, outcome="validation_failed",
                model_requested=self._client.model_name, validation_errors=errors,
            )
        )  # fmt: skip


def _require_written(prompt: Prompt, path: Path) -> Prompt:
    if prompt.version.endswith("-v0"):
        raise ConfigError(f"prompts/{path.name}", "is still an unwritten placeholder")
    return prompt


def build_extractor(settings: Settings, log: InteractionLog | None = None) -> Extractor:
    """The real extractor: the frozen prompts from ``prompts/`` and the real SDK client."""
    log = log or InteractionLog(secrets=[settings.gemini_api_key])
    extraction_path, repair_path = PROMPTS_DIR / "extraction.md", PROMPTS_DIR / "schema_repair.md"
    return Extractor(
        GeminiClient(settings, log),
        log,
        _require_written(load_prompt(extraction_path), extraction_path),
        _require_written(load_prompt(repair_path), repair_path),
    )
