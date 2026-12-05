"""Thin Gemini client wrapper (SPEC §9.1, §16.3).

One call is one attempt. The wrapper accepts only a ``RedactedImage`` (anything else raises
before any record is written or any request is made), sends one request with temperature 0 and
a JSON response schema, writes exactly one interaction record whatever happens, and raises
typed errors with sanitized messages. Retries, schema repair, caching and extraction logic
belong to ``extractor.py``. The API key is never logged or put in an error.
"""

from __future__ import annotations

import math
import re
import subprocess
import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Protocol

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

import imaging
from cache import GENERATION, cache_key, canonical_json, sha256_hex
from config import ModelError, Settings
from imaging import Preprocessed
from interaction_log import InteractionLog, InteractionRecord, Kind, Outcome, scrub_text
from redaction import RedactedImage, require_redacted

REQUEST_TIMEOUT_MS = 120_000
#: Free-form answers are plain text, not JSON (SPEC §9.3); temperature stays 0.
FREEFORM_GENERATION: dict[str, Any] = {"temperature": 0, "response_mime_type": "text/plain"}
_BLOCK_FINISH = {"SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "IMAGE_SAFETY", "RECITATION"}
_HEADER = re.compile(
    r"\A---\nname: (?P<name>\w+)\nversion: (?P<version>[\w.-]+)\nstage: (?P<stage>\w+)\n---\n"
)


class TransientModelError(ModelError):
    """A 429, 5xx or timeout: the caller may retry within the bounds of SPEC §9.6.

    ``retry_after`` is the delay in seconds the provider asked for, when it gave one.
    """

    def __init__(
        self, message: str, http_status: int | None = None, retry_after: float | None = None
    ) -> None:
        super().__init__(message)
        self.http_status = http_status
        self.retry_after = retry_after


class ModelsSdk(Protocol):
    """The part of ``genai.Client`` that is used (so tests can supply a fake)."""

    @property
    def models(self) -> Any: ...


@dataclass(frozen=True)
class Prompt:
    """A prompt file's header fields, content hash and body."""

    name: str
    version: str
    sha256: str
    text: str = field(repr=False)


def load_prompt(path: Path) -> Prompt:
    """Read a prompt file with its front-matter header (SPEC §9.5); the whole file is sent."""
    raw = path.read_text(encoding="utf-8")
    match = _HEADER.match(raw)
    if match is None:
        raise ModelError(f"{path.name}: missing or malformed prompt header")
    return Prompt(match["name"], match["version"], sha256_hex(raw), raw[match.end() :].strip())


@dataclass(frozen=True)
class GenerationResult:
    """What one successful attempt produced."""

    record_id: str
    text: str = field(repr=False)
    finish_reason: str | None
    model_version: str | None
    usage: dict[str, int]
    cache_key: str


@dataclass(frozen=True)
class ModelInfo:
    """One model that supports ``generateContent``."""

    name: str
    display_name: str
    input_token_limit: int | None
    output_token_limit: int | None


def _seconds(value: object) -> float | None:
    """Seconds from ``"34"``, ``"34s"``, ``"0.5s"`` or an HTTP date; ``None`` if unusable."""
    text = str(value).strip().lower()
    try:
        seconds = float(text.removesuffix("s"))
    except ValueError:
        try:
            when = parsedate_to_datetime(str(value).strip())
        except (TypeError, ValueError):
            return None
        seconds = (when - datetime.now(when.tzinfo or UTC)).total_seconds()
    return max(0.0, seconds) if math.isfinite(seconds) else None


def retry_delay(exc: BaseException) -> float | None:
    """The retry delay in seconds the provider asked for, or ``None``.

    Reads the ``Retry-After`` response header, then the ``RetryInfo`` entry of the error body
    (``retryDelay``). Nothing else in the error is read or kept.
    """
    headers: Any = getattr(getattr(exc, "response", None), "headers", None)
    try:
        # A plain dict is case-sensitive and httpx headers are not, so compare lower-cased names.
        pairs = list(headers.items()) if headers is not None else []
        header = next((v for k, v in pairs if str(k).lower() == "retry-after"), None)
    except (AttributeError, TypeError):
        header = None
    if header is not None and (seconds := _seconds(header)) is not None:
        return seconds
    body = getattr(exc, "details", None)
    error = body.get("error") if isinstance(body, dict) else None
    entries = error.get("details") if isinstance(error, dict) else None
    for entry in entries if isinstance(entries, list) else []:
        if not (isinstance(entry, dict) and str(entry.get("@type", "")).endswith("RetryInfo")):
            continue
        if (seconds := _seconds(entry.get("retryDelay", ""))) is not None:
            return seconds
    return None


def is_daily_quota_exhausted(exc: BaseException) -> bool:
    """True for a 429 whose ``QuotaFailure`` details name a per-day quota.

    Only the structured details are read (``quotaId`` or ``quotaMetric`` containing ``PerDay`` or
    ``Daily``). A 429 without such details is treated as an ordinary transient error.
    """
    if getattr(exc, "code", None) != 429:
        return False
    body = getattr(exc, "details", None)
    error = body.get("error") if isinstance(body, dict) else None
    entries = error.get("details") if isinstance(error, dict) else None
    for entry in entries if isinstance(entries, list) else []:
        if not (isinstance(entry, dict) and str(entry.get("@type", "")).endswith("QuotaFailure")):
            continue
        violations = entry.get("violations")
        for violation in violations if isinstance(violations, list) else []:
            if not isinstance(violation, dict):
                continue
            text = f"{violation.get('quotaId', '')} {violation.get('quotaMetric', '')}".lower()
            if "perday" in text or "daily" in text:
                return True
    return False


QUOTA_TEXT_CHARS = 120
QUOTA_MAX_VIOLATIONS = 8
QUOTA_MAX_DIMENSIONS = 10


def _quota_text(value: Any) -> str | None:
    """A short string, or ``None`` for anything that is not a string."""
    return value[:QUOTA_TEXT_CHARS] if isinstance(value, str) else None


def quota_diagnostics(exc: BaseException) -> dict[str, Any]:
    """The diagnostic fields of a 429, and nothing else of the error.

    Keeps only, for each ``QuotaFailure`` violation, ``quotaId``, ``quotaMetric`` and
    ``quotaDimensions`` (string keys and values, truncated), plus the retry delay in seconds
    (``Retry-After`` header, then ``RetryInfo``). The raw error body, message, headers and
    every other detail are dropped. Returns ``{}`` for anything that is not a 429, and for a
    429 with nothing to report. Used for the log only; it never changes how an error is handled.
    """
    if getattr(exc, "code", None) != 429:
        return {}
    violations: list[dict[str, Any]] = []
    body = getattr(exc, "details", None)
    error = body.get("error") if isinstance(body, dict) else None
    entries = error.get("details") if isinstance(error, dict) else None
    for entry in entries if isinstance(entries, list) else []:
        if not (isinstance(entry, dict) and str(entry.get("@type", "")).endswith("QuotaFailure")):
            continue
        listed = entry.get("violations")
        for violation in listed if isinstance(listed, list) else []:
            if not isinstance(violation, dict) or len(violations) >= QUOTA_MAX_VIOLATIONS:
                continue
            kept: dict[str, Any] = {}
            for name in ("quotaId", "quotaMetric"):
                if (text := _quota_text(violation.get(name))) is not None:
                    kept[name] = text
            dimensions = violation.get("quotaDimensions")
            if isinstance(dimensions, dict):
                pairs = {
                    key[:QUOTA_TEXT_CHARS]: text
                    for key, value in list(dimensions.items())[:QUOTA_MAX_DIMENSIONS]
                    if isinstance(key, str) and (text := _quota_text(value)) is not None
                }
                if pairs:
                    kept["quotaDimensions"] = pairs
            if kept:
                violations.append(kept)
    details: dict[str, Any] = {}
    if violations:
        details["violations"] = violations
    delay = retry_delay(exc)
    if delay is not None:
        details["retry_delay_seconds"] = delay
    return details


_NETWORK_NAMES = (
    "Timeout",
    "ConnectError",
    "ConnectionError",
    "NetworkError",
    "ReadError",
    "RemoteProtocolError",
    "ProtocolError",
)


def _typed(error: ModelError, kind: str, note: str = "") -> Any:
    """``error`` with its kind (and a caveat) set; returns it so it can be raised inline."""
    error.kind = kind
    error.note = note
    return error


def _is_key_problem(exc: BaseException, detail: str) -> bool:
    """True when the provider says the API key is missing, wrong or not enabled."""
    text = f"{detail} {getattr(exc, 'status', '')}".lower()
    return "api key" in text or "api_key_invalid" in text or "permission_denied" in text


def _is_network_error(exc: BaseException, name: str) -> bool:
    return isinstance(exc, OSError | TimeoutError) or any(part in name for part in _NETWORK_NAMES)


def build_sdk_client(api_key: str, timeout_ms: int = REQUEST_TIMEOUT_MS) -> genai.Client:
    """The real SDK client. SDK-level retries are off (attempts=1) so every attempt is logged."""
    options = types.HttpOptions(
        timeout=timeout_ms, retry_options=types.HttpRetryOptions(attempts=1)
    )
    return genai.Client(api_key=api_key, http_options=options)


def _git_state() -> tuple[str, bool]:
    try:
        head = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, timeout=5, check=True,
            cwd=Path(__file__).resolve().parent,
        ).stdout.strip()  # fmt: skip
        dirty = subprocess.run(
            ["git", "status", "--porcelain"],
            capture_output=True, text=True, timeout=5, check=True,
            cwd=Path(__file__).resolve().parent,
        ).stdout.strip()  # fmt: skip
    except (OSError, subprocess.SubprocessError):
        return "", False
    return head, bool(dirty)


class GeminiClient:
    """Sends one redacted, preprocessed image and a prompt; logs every attempt."""

    def __init__(
        self,
        settings: Settings,
        log: InteractionLog,
        sdk: ModelsSdk | None = None,
        *,
        stage: str | None = None,
    ) -> None:
        self._settings = settings
        self._log = log
        self._secrets: Sequence[str] = (settings.gemini_api_key,)
        self._sdk: ModelsSdk = sdk or build_sdk_client(settings.gemini_api_key)
        self._stage = settings.stage if stage is None else stage

    @property
    def model_name(self) -> str:
        return self._settings.model_name

    def list_models(self) -> list[ModelInfo]:
        """Models that support ``generateContent``, from ``client.models.list()``."""
        try:
            found = [
                ModelInfo(
                    (m.name or "").removeprefix("models/"),
                    m.display_name or "",
                    m.input_token_limit,
                    m.output_token_limit,
                )
                for m in self._sdk.models.list()
                if "generateContent" in (m.supported_actions or [])
            ]
        except Exception as exc:
            raise self._classify(exc)[0] from None
        return sorted(found, key=lambda m: m.name)

    def _clean(self, text: str) -> str:
        return scrub_text(text, self._secrets)

    def _classify(self, exc: BaseException) -> tuple[ModelError, Outcome, int | None]:
        """Map an SDK or transport error to (typed error, outcome, http status).

        The typed error carries ``kind`` (``daily_quota``, ``rate_limit``, ``auth``, ``network``,
        ``server`` or ``other``) so the page never has to read the message to tell them apart.
        """
        status = getattr(exc, "code", None)
        status = status if isinstance(status, int) else None
        detail = self._clean(str(getattr(exc, "message", None) or type(exc).__name__))[:300]
        name = type(exc).__name__
        if is_daily_quota_exhausted(exc):
            error = ModelError(f"{name}: daily quota exhausted")
            return _typed(error, "daily_quota"), "model_error", status
        if status == 429:
            error = TransientModelError(f"{name}: {detail}", status, retry_delay(exc))
            known = bool(quota_diagnostics(exc).get("violations"))
            note = (
                ""
                if known
                else "Could not tell a daily limit from a per-minute one; treated as per-minute."
            )
            return _typed(error, "rate_limit", note), "transient_error", status
        if status in (401, 403) or _is_key_problem(exc, detail):
            return _typed(ModelError(f"{name}: {detail}"), "auth"), "model_error", status
        if isinstance(exc, genai_errors.ServerError) or (status is not None and status >= 500):
            error = TransientModelError(f"{name}: {detail}", status, retry_delay(exc))
            return _typed(error, "server"), "transient_error", status
        if _is_network_error(exc, name):
            error = TransientModelError(f"{name}: {detail}", status, retry_delay(exc))
            return _typed(error, "network"), "transient_error", status
        return ModelError(f"{name}: {detail}"), "model_error", status

    def _key(
        self,
        redacted: RedactedImage,
        prepared: Preprocessed,
        prompt: Prompt,
        schema_hash: str,
        original_sha256: str,
    ) -> str:
        return cache_key(
            masked_image_sha256=prepared.sha256,
            original_sha256=original_sha256,
            redaction_entry_sha256=redacted.entry_sha256,
            preprocess_version=imaging.PREPROCESS_VERSION,
            max_side=self._settings.max_image_side,
            model=self._settings.model_name,
            prompt_sha256=prompt.sha256,
            response_schema_sha256=schema_hash,
        )

    def request_key(
        self, image: RedactedImage, prompt: Prompt, schema: dict[str, Any], original_sha256: str
    ) -> str:
        """The cache key (SPEC §9.7) that ``generate`` would use. Sends and logs nothing."""
        redacted = require_redacted(image)
        prepared = imaging.preprocess(redacted.image, self._settings.max_image_side)
        schema_hash = sha256_hex(canonical_json(schema))
        return self._key(redacted, prepared, prompt, schema_hash, original_sha256)

    def generate(
        self,
        image: RedactedImage,
        prompt: Prompt,
        schema: dict[str, Any],
        *,
        kind: Kind,
        bill_request_id: str | None = None,
        run_id: str = "",
        parent_record_id: str | None = None,
        attempt: int = 1,
        original_sha256: str = "",
    ) -> GenerationResult:
        """One attempt: preprocess, send, log. Raises ``ModelError`` (or a subclass) on failure.

        ``image`` must be a ``RedactedImage``; any other type raises ``TypeError`` before
        anything is logged or sent.
        """
        redacted = require_redacted(image)
        prepared = imaging.preprocess(redacted.image, self._settings.max_image_side)
        schema_hash = sha256_hex(canonical_json(schema))
        key = self._key(redacted, prepared, prompt, schema_hash, original_sha256)
        commit, dirty = _git_state()
        record = InteractionRecord(
            kind=kind,
            bill_request_id=bill_request_id or str(uuid.uuid4()),
            bill_id=redacted.bill_id,
            run_id=run_id,
            parent_record_id=parent_record_id,
            attempt=attempt,
            stage=self._stage,
            model_requested=self._settings.model_name,
            sdk_version=genai.__version__,
            prompt_name=prompt.name,
            prompt_version=prompt.version,
            prompt_sha256=prompt.sha256,
            rendered_prompt=prompt.text,
            response_schema_sha256=schema_hash,
            generation_settings=dict(GENERATION),
            original_sha256=original_sha256,
            masked_sha256=prepared.sha256,
            redaction_entry_sha256=redacted.entry_sha256,
            mask_count=redacted.mask_count,
            cache_key=key,
            cache="miss",
            git_commit=commit,
            git_dirty=dirty,
        )
        try:
            with self._log.attempt(record):
                return self._send(record, prepared, prompt, schema, key)
        except ModelError as exc:
            exc.record_id = record.record_id
            raise

    def generate_text(
        self,
        prompt: Prompt,
        content: str,
        *,
        bill_id: str = "",
        bill_request_id: str | None = None,
        run_id: str = "",
        parent_record_id: str | None = None,
        attempt: int = 1,
    ) -> GenerationResult:
        """One text-only attempt for a free-form answer (SPEC §9.3): no image, no cache.

        The request is the prompt text followed by ``content`` (built from validated objects by
        the caller). The record has ``kind="freeform"`` and empty image fields; the plain-text
        answer is in ``GenerationResult.text``. Raises ``ModelError`` (or a subclass) on failure.
        """
        rendered = f"{prompt.text}\n\n{content}"
        commit, dirty = _git_state()
        record = InteractionRecord(
            kind="freeform",
            bill_request_id=bill_request_id or str(uuid.uuid4()),
            bill_id=bill_id,
            run_id=run_id,
            parent_record_id=parent_record_id,
            attempt=attempt,
            stage=self._stage,
            model_requested=self._settings.model_name,
            sdk_version=genai.__version__,
            prompt_name=prompt.name,
            prompt_version=prompt.version,
            prompt_sha256=prompt.sha256,
            rendered_prompt=rendered,
            generation_settings=dict(FREEFORM_GENERATION),
            cache="miss",
            git_commit=commit,
            git_dirty=dirty,
        )
        config = types.GenerateContentConfig(
            temperature=FREEFORM_GENERATION["temperature"],
            response_mime_type=FREEFORM_GENERATION["response_mime_type"],
        )
        try:
            with self._log.attempt(record):
                return self._call(record, [rendered], config, "")
        except ModelError as exc:
            exc.record_id = record.record_id
            raise

    def _send(
        self,
        record: InteractionRecord,
        prepared: Preprocessed,
        prompt: Prompt,
        schema: dict[str, Any],
        key: str,
    ) -> GenerationResult:
        config = types.GenerateContentConfig(
            temperature=GENERATION["temperature"],
            response_mime_type=GENERATION["response_mime_type"],
            response_json_schema=schema,
        )
        part = types.Part.from_bytes(data=prepared.png, mime_type=imaging.MIME_TYPE)
        return self._call(record, [part, prompt.text], config, key)

    def _call(
        self,
        record: InteractionRecord,
        contents: list[Any],
        config: types.GenerateContentConfig,
        key: str,
    ) -> GenerationResult:
        """Send one request, fill the record from the response and return the text."""
        try:
            response = self._sdk.models.generate_content(
                model=self._settings.model_name, contents=contents, config=config
            )
        except Exception as exc:
            error, record.outcome, record.http_status = self._classify(exc)
            record.error_class = type(exc).__name__
            record.error_message = str(error)
            try:
                record.quota_details = quota_diagnostics(exc)
            except Exception:  # diagnostics are best-effort and must never mask the real error
                record.quota_details = {}
            raise error from None

        record.model_version_reported = response.model_version
        candidates = response.candidates or []
        finish = candidates[0].finish_reason if candidates else None
        record.finish_reason = getattr(finish, "name", None) or (str(finish) if finish else None)
        meta = response.usage_metadata
        if meta is not None:
            record.usage = {
                name: int(value)
                for name, value in (
                    ("prompt_tokens", meta.prompt_token_count),
                    ("output_tokens", meta.candidates_token_count),
                    ("total_tokens", meta.total_token_count),
                )
                if value is not None
            }
        feedback = response.prompt_feedback
        if (
            feedback is not None and feedback.block_reason
        ) or record.finish_reason in _BLOCK_FINISH:
            record.outcome = "blocked"
            record.error_class = "SafetyBlock"
            record.error_message = f"response blocked ({record.finish_reason or 'prompt feedback'})"
            raise _typed(ModelError(record.error_message), "empty")
        text = response.text
        if not text:
            record.outcome = "model_error"
            record.error_class = "EmptyResponse"
            record.error_message = "the model returned no text"
            raise _typed(ModelError(record.error_message), "empty")
        record.raw_response_text = text
        return GenerationResult(
            record.record_id, text, record.finish_reason, record.model_version_reported,
            dict(record.usage), key,
        )  # fmt: skip
