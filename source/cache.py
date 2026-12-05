"""Cache-key helpers (SPEC §9.7). Keys, plus a small file store.

The key covers every input that can change a response, so a changed image, redaction entry,
preprocessing, model, prompt or schema can never reuse an old answer. Entries live in
``config.CACHE_DIR`` (git-ignored) and hold raw model text, so they are local data.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from config import CACHE_DIR

__all__ = [
    "CACHE_DIR",
    "GENERATION",
    "CacheEntry",
    "cache_key",
    "canonical_json",
    "read_entry",
    "sha256_hex",
    "write_entry",
]

_KEY_RE = re.compile(r"[0-9a-f]{64}")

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


@dataclass(frozen=True)
class CacheEntry:
    """A cached raw response and the record that produced it (SPEC §9.7)."""

    key: str
    record_id: str
    text: str = field(repr=False)


def _path(directory: Path, key: str) -> Path:
    if not _KEY_RE.fullmatch(key):
        raise ValueError("cache key must be 64 lowercase hex digits")
    return directory / f"{key}.json"


def read_entry(key: str, directory: Path = CACHE_DIR) -> CacheEntry | None:
    """The entry for ``key``, or ``None`` if it is missing or unreadable (treated as a miss)."""
    try:
        data = json.loads(_path(directory, key).read_text(encoding="utf-8"))
        if data["key"] != key or not isinstance(data["text"], str):
            return None
        return CacheEntry(key, str(data["record_id"]), data["text"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def write_entry(entry: CacheEntry, directory: Path = CACHE_DIR) -> None:
    """Store ``entry`` atomically. The caller has validated the text; it is re-validated on read."""
    path = _path(directory, entry.key)
    directory.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    payload = {"key": entry.key, "record_id": entry.record_id, "text": entry.text}
    temporary.write_text(canonical_json(payload), encoding="utf-8")
    os.replace(temporary, path)
