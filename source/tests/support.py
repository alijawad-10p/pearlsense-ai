"""Shared helpers for the extractor and pipeline tests: fake SDK, synthetic approved images."""

from __future__ import annotations

from collections import deque
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from google.genai import errors as genai_errors
from PIL import Image

import imaging
import redaction
from cache import sha256_hex
from config import Settings
from extractor import Extractor
from gemini_client import GeminiClient, Prompt
from interaction_log import InteractionLog
from redaction import RedactionConfig

SIZE = (80, 60)
EXTRACTION = Prompt("extraction", "extraction-v1", "a" * 64, "Read the bill.")
REPAIR = Prompt("schema_repair", "schema_repair-v1", "b" * 64, "Fix the listed errors.")


def settings() -> Settings:
    return Settings("google", "model-x", "AIza" + "k" * 35, 3072, "")


def reply(text: str) -> SimpleNamespace:
    return SimpleNamespace(
        text=text,
        model_version="model-x-001",
        candidates=[SimpleNamespace(finish_reason=SimpleNamespace(name="STOP"))],
        prompt_feedback=None,
        usage_metadata=SimpleNamespace(
            prompt_token_count=1, candidates_token_count=1, total_token_count=2
        ),
    )


def server_error(
    header: str | None = None, body_delay: str | None = None, code: int = 503
) -> genai_errors.APIError:
    """A transient API error, optionally with a ``Retry-After`` header or a ``RetryInfo`` body."""
    error: dict[str, Any] = {"message": "busy"}
    if body_delay is not None:
        error["details"] = [
            {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": body_delay}
        ]
    response = SimpleNamespace(headers={"retry-after": header}) if header is not None else None
    cls = genai_errors.ClientError if code == 429 else genai_errors.ServerError
    return cls(code, {"error": error}, response)


def quota_error(quota_id: str, header: str | None = None) -> genai_errors.APIError:
    """A 429 whose ``QuotaFailure`` details name ``quota_id``."""
    details = [
        {
            "@type": "type.googleapis.com/google.rpc.QuotaFailure",
            "violations": [{"quotaMetric": "generate_content_requests", "quotaId": quota_id}],
        }
    ]
    response = SimpleNamespace(headers={"retry-after": header}) if header is not None else None
    return genai_errors.ClientError(
        429, {"error": {"message": "quota", "details": details}}, response
    )


def client_error() -> genai_errors.ClientError:
    return genai_errors.ClientError(400, {"error": {"message": "bad"}})


class ScriptedModels:
    """Returns or raises the next scripted item for each ``generate_content`` call."""

    def __init__(self, *script: Any) -> None:
        self.script = deque(script)
        self.calls: list[dict[str, Any]] = []

    def generate_content(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        item = self.script.popleft()
        if isinstance(item, BaseException):
            raise item
        return item

    def prompt_text(self, call: int) -> str:
        return str(self.calls[call]["contents"][1])


def make_extractor(
    tmp_path: Path, models: ScriptedModels, sleeps: list[float] | None = None
) -> tuple[Extractor, Path]:
    log_path = tmp_path / "llm.jsonl"
    log = InteractionLog(log_path, secrets=[settings().gemini_api_key])
    client = GeminiClient(settings(), log, SimpleNamespace(models=models))
    extractor = Extractor(
        client, log, EXTRACTION, REPAIR, cache_dir=tmp_path / "cache",
        sleep=(sleeps if sleeps is not None else []).append,
    )  # fmt: skip
    return extractor, log_path


def approved_image(bill_id: str = "IESCO_0001") -> tuple[redaction.RedactedImage, str]:
    img = Image.new("RGB", SIZE, (200, 160, 100))
    digest = sha256_hex(bill_id)
    entry = redaction.Entry(
        original_sha256=digest, width=SIZE[0], height=SIZE[1], reviewed=False,
        regions=[redaction.Region(box=(2, 2, 20, 12), reason="person_name")],
    )  # fmt: skip
    shown = redaction.preview(img, digest, bill_id, entry)
    config = RedactionConfig.model_validate({bill_id: redaction.approve(entry, shown)})
    return redaction.redact(img, digest, bill_id, config), digest


def bills_folder(
    tmp_path: Path, approved: tuple[str, ...], unapproved: tuple[str, ...] = ()
) -> tuple[Path, RedactionConfig]:
    """A folder of synthetic bill images, each with an approved or an unreviewed entry."""
    folder = tmp_path / "bills"
    folder.mkdir()
    entries: dict[str, redaction.Entry] = {}
    for bill_id in (*approved, *unapproved):
        img = Image.new("RGB", SIZE, (200 + len(entries), 160, 100))
        path = folder / f"{bill_id}.png"
        img.save(path)
        digest = imaging.load_image(path)[1]
        entry = redaction.Entry(
            original_sha256=digest, width=SIZE[0], height=SIZE[1], reviewed=False,
            regions=[redaction.Region(box=(2, 2, 20, 12), reason="person_name")],
        )  # fmt: skip
        if bill_id in approved:
            entry = redaction.approve(entry, redaction.preview(img, digest, bill_id, entry))
        entries[bill_id] = entry
    return folder, RedactionConfig.model_validate(entries)
