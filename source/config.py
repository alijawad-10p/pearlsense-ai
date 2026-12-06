"""Environment variables, constants and typed errors (SPEC §13.4, §17).

This is the only module that reads the process environment. Values are
validated at start-up and a bad value raises ``ConfigError`` that names the
variable.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

SOURCE_DIR = Path(__file__).resolve().parent
REPO_ROOT = SOURCE_DIR.parent
ENV_FILE = SOURCE_DIR / ".env"
LOG_DIR = SOURCE_DIR / "logs"
LLM_LOG_PATH = LOG_DIR / "llm_calls.jsonl"
ERROR_LOG_PATH = LOG_DIR / "errors.log"  # local stack traces (SPEC §13.4), git-ignored
TRAJECTORY_DIR = SOURCE_DIR / "trajectory"
#: The organizer bundle, unzipped at the repository root (git-ignored).
CHALLENGE_DIR = REPO_ROOT / "Challenge - 001"
TEMPLATES_DIR = SOURCE_DIR / "data" / "templates"
REDACTION_CONFIG_PATH = SOURCE_DIR / "data" / "redaction.json"
GROUND_TRUTH_TRAIN_DIR = SOURCE_DIR / "tests" / "ground_truth" / "train"
MASKED_DIR = SOURCE_DIR / ".masked"
CACHE_DIR = SOURCE_DIR / ".cache"  # git-ignored (SPEC §9.7)

#: Every environment variable the code reads. ``.env.example`` must list exactly these.
ENV_VARS: tuple[str, ...] = (
    "MODEL_PROVIDER",
    "MODEL_NAME",
    "GEMINI_API_KEY",
    "MAX_IMAGE_SIDE",
    "PEARLSENSE_STAGE",
)

SUPPORTED_PROVIDER = "google"
#: The only models the app, the batch run, the Q&A and the evaluation scripts accept.
DEFAULT_MODEL = "gemini-3.5-flash-lite"
ALLOWED_MODELS: tuple[str, ...] = (
    DEFAULT_MODEL,
    "gemini-3.5-flash",
    "gemini-3.1-flash",
    "gemini-3.1-flash-lite",
)
DEFAULT_MAX_IMAGE_SIDE = 3072
MIN_IMAGE_SIDE = 256
MAX_IMAGE_SIDE_LIMIT = 8192
_API_KEY_PLACEHOLDER = "your-api-key-here"


class PearlSenseError(Exception):
    """Base class for every typed error raised by the application."""


class ConfigError(PearlSenseError):
    """Missing or invalid configuration; the message starts with the variable name."""

    def __init__(self, variable: str, message: str) -> None:
        super().__init__(f"{variable}: {message}")
        self.variable = variable


class ImageError(PearlSenseError):
    """Unreadable, unsupported or empty image."""


class RedactionError(PearlSenseError):
    """Missing, unreviewed, mismatched or invalid redaction entry, or a failed pixel check."""


class ModelError(PearlSenseError):
    """API failure after retries, exhausted quota or a safety block.

    ``record_id`` is the interaction record of the failed attempt, when there was one.
    """

    record_id: str = ""
    # What kind of failure this was, for the plain-language message (see errors.py).
    kind: str = "other"
    retry_after: float | None = None  # seconds the provider asked us to wait, when it said
    note: str = ""  # a caveat for the technical details, for example "kind guessed"


class ExtractionError(PearlSenseError):
    """Extraction response still invalid after the single schema-repair request."""


class TemplateError(PearlSenseError):
    """Missing template, unknown question_id, missing image or missing bills folder."""


@dataclass(frozen=True)
class Settings:
    """Validated runtime settings. The API key is excluded from ``repr``."""

    model_provider: str
    model_name: str
    gemini_api_key: str = field(repr=False)
    max_image_side: int
    stage: str


def _parse_max_image_side(raw: str | None) -> int:
    if raw is None or raw.strip() == "":
        return DEFAULT_MAX_IMAGE_SIDE
    try:
        value = int(raw.strip())
    except ValueError as exc:
        raise ConfigError("MAX_IMAGE_SIDE", f"must be an integer, got {raw!r}") from exc
    if not MIN_IMAGE_SIDE <= value <= MAX_IMAGE_SIDE_LIMIT:
        raise ConfigError(
            "MAX_IMAGE_SIDE",
            f"must be between {MIN_IMAGE_SIDE} and {MAX_IMAGE_SIDE_LIMIT}, got {value}",
        )
    return value


def load_settings(env: Mapping[str, str] | None = None, *, require_model: bool = True) -> Settings:
    """Validate and return the settings.

    With ``env=None`` the real environment is used, after loading ``source/.env``
    without overriding variables that are already set. Pass ``require_model=False``
    for work that makes no model call (redaction previews, tests, exports).
    """
    if env is None:
        load_dotenv(ENV_FILE, override=False)
        env = os.environ

    provider = (env.get("MODEL_PROVIDER") or SUPPORTED_PROVIDER).strip()
    if provider != SUPPORTED_PROVIDER:
        raise ConfigError("MODEL_PROVIDER", f"only {SUPPORTED_PROVIDER!r} is supported")

    model_name = (env.get("MODEL_NAME") or "").strip()
    if model_name.startswith("<"):  # the placeholder from .env.example means "not set"
        model_name = ""
    model_name = model_name or DEFAULT_MODEL
    if model_name not in ALLOWED_MODELS:
        raise ConfigError(
            "MODEL_NAME",
            f"{model_name!r} is not an allowed model; use one of: {', '.join(ALLOWED_MODELS)}",
        )
    api_key = (env.get("GEMINI_API_KEY") or "").strip()
    key_missing = api_key in ("", _API_KEY_PLACEHOLDER) or api_key.startswith("<")
    if require_model and key_missing:
        raise ConfigError("GEMINI_API_KEY", "set your Gemini API key in source/.env")

    return Settings(
        model_provider=provider,
        model_name=model_name,
        gemini_api_key=api_key,
        max_image_side=_parse_max_image_side(env.get("MAX_IMAGE_SIDE")),
        stage=(env.get("PEARLSENSE_STAGE") or "").strip(),
    )
