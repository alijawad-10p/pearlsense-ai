"""Cache-key helpers (SPEC §9.7). Keys only: no response is stored or read here yet.

The key covers every input that can change a response, so a changed image, redaction entry,
preprocessing, model, prompt or schema can never reuse an old answer. Entries will live in
``config.CACHE_DIR`` (git-ignored).
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from config import CACHE_DIR

__all__ = ["CACHE_DIR", "GENERATION", "cache_key", "canonical_json", "sha256_hex"]

#: Generation settings that are fixed for every request (SPEC §9.1).
GENERATION: dict[str, Any] = {"temperature": 0, "response_mime_type": "application/json"}


def canonical_json(value: Any) -> str:
    """Stable JSON text: sorted keys, no spaces, ASCII only."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def sha256_hex(value: str | bytes) -> str:
    data = value.encode("utf-8") if isinstance(value, str) else value
    return hashlib.sha256(data).hexdigest()


def cache_key(
    *,
    masked_image_sha256: str,
    original_sha256: str,
    redaction_entry_sha256: str,
    preprocess_version: str,
    max_side: int,
    model: str,
    prompt_sha256: str,
    response_schema_sha256: str,
) -> str:
    """SHA-256 of the canonical JSON of every request input (SPEC §9.7)."""
    return sha256_hex(
        canonical_json(
            {
                "masked_image_sha256": masked_image_sha256,
                "original_sha256": original_sha256,
                "redaction_config_sha256": redaction_entry_sha256,
                "preprocess": {
                    "version": preprocess_version,
                    "max_side": max_side,
                    "format": "PNG",
                },
                "model": model,
                "prompt_sha256": prompt_sha256,
                "response_schema_sha256": response_schema_sha256,
                "generation": GENERATION,
            }
        )
    )
