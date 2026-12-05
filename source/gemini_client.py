"""Thin Gemini client wrapper (SPEC §9.1, §16.3).

One call is one attempt. The wrapper accepts only a ``RedactedImage`` (anything else raises
before any record is written or any request is made), sends one request with temperature 0 and
a JSON response schema, writes exactly one interaction record whatever happens, and raises
typed errors with sanitized messages. Retries, schema repair, caching and extraction logic
belong to the extractor, which is not built yet. The API key is never logged or put in an error.
"""

from __future__ import annotations

import re
import subprocess
import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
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
_BLOCK_FINISH = {"SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "IMAGE_SAFETY", "RECITATION"}
_HEADER = re.compile(
    r"\A---\nname: (?P<name>\w+)\nversion: (?P<version>[\w.-]+)\nstage: (?P<stage>\w+)\n---\n"
)


class TransientModelError(ModelError):
    """A 429, 5xx or timeout: the caller may retry within the bounds of SPEC §9.6."""

    def __init__(self, message: str, http_status: int | None = None) -> None:
        super().__init__(message)
        self.http_status = http_status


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
        """Map an SDK or transport error to (typed error, outcome, http status)."""
        status = getattr(exc, "code", None)
        status = status if isinstance(status, int) else None
        detail = self._clean(str(getattr(exc, "message", None) or type(exc).__name__))[:300]
        name = type(exc).__name__
        if isinstance(exc, genai_errors.ServerError) or status == 429 or "Timeout" in name:
            return TransientModelError(f"{name}: {detail}", status), "transient_error", status
        return ModelError(f"{name}: {detail}"), "model_error", status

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
        key = cache_key(
            masked_image_sha256=prepared.sha256,
            original_sha256=original_sha256,
            redaction_entry_sha256=redacted.entry_sha256,
            preprocess_version=imaging.PREPROCESS_VERSION,
            max_side=self._settings.max_image_side,
            model=self._settings.model_name,
            prompt_sha256=prompt.sha256,
            response_schema_sha256=schema_hash,
        )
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
        with self._log.attempt(record):
            return self._send(record, prepared, prompt, schema, key)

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
        try:
            response = self._sdk.models.generate_content(
                model=self._settings.model_name, contents=[part, prompt.text], config=config
            )
        except Exception as exc:
            error, record.outcome, record.http_status = self._classify(exc)
            record.error_class = type(exc).__name__
            record.error_message = str(error)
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
            raise ModelError(record.error_message)
        text = response.text
        if not text:
            record.outcome = "model_error"
            record.error_class = "EmptyResponse"
            record.error_message = "the model returned no text"
            raise ModelError(record.error_message)
        record.raw_response_text = text
        return GenerationResult(
            record.record_id, text, record.finish_reason, record.model_version_reported,
            dict(record.usage), key,
        )  # fmt: skip
