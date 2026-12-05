"""Cache-key tests (SPEC §9.7). Keys only; nothing is read from or written to disk."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

import cache
from cache import CacheEntry, cache_key, canonical_json, read_entry, sha256_hex, write_entry
from config import CACHE_DIR, SOURCE_DIR

BASE: dict[str, Any] = {
    "masked_image_sha256": "a" * 64,
    "original_sha256": "b" * 64,
    "redaction_entry_sha256": "c" * 64,
    "preprocess_version": "1",
    "max_side": 3072,
    "model": "model-x",
    "prompt_sha256": "d" * 64,
    "response_schema_sha256": "e" * 64,
}


def test_the_cache_directory_is_source_cache_and_is_ignored() -> None:
    assert CACHE_DIR == SOURCE_DIR / ".cache" and cache.CACHE_DIR == CACHE_DIR
    ignore = (SOURCE_DIR.parent / ".gitignore").read_text(encoding="utf-8")
    assert "/source/.cache/" in ignore.splitlines()


def test_the_key_is_stable_and_a_sha256() -> None:
    assert cache_key(**BASE) == cache_key(**BASE)
    assert len(cache_key(**BASE)) == 64 and int(cache_key(**BASE), 16) >= 0


@pytest.mark.parametrize("field", sorted(BASE))
def test_every_input_changes_the_key(field: str) -> None:
    changed = dict(BASE)
    changed[field] = 1 if field == "max_side" and BASE[field] != 1 else "z" * 64
    if field in ("preprocess_version", "model"):
        changed[field] = "other"
    if field == "max_side":
        changed[field] = 2048
    assert cache_key(**changed) != cache_key(**BASE)


def test_canonical_json_is_order_independent_and_compact() -> None:
    assert canonical_json({"b": 1, "a": [2, "é"]}) == '{"a":[2,"\\u00e9"],"b":1}'
    assert canonical_json({"a": 1, "b": 2}) == canonical_json({"b": 2, "a": 1})


def test_sha256_hex_accepts_text_and_bytes() -> None:
    assert sha256_hex("abc") == sha256_hex(b"abc")
    assert sha256_hex("abc").startswith("ba7816bf")


def test_entries_round_trip_and_bad_files_are_misses(tmp_path: Path) -> None:
    key = "a" * 64
    assert read_entry(key, tmp_path) is None
    write_entry(CacheEntry(key, "rec-1", '{"x": "é"}'), tmp_path)
    assert read_entry(key, tmp_path) == CacheEntry(key, "rec-1", '{"x": "é"}')
    assert not list(tmp_path.glob("*.tmp"))
    (tmp_path / f"{key}.json").write_text("[1]", encoding="utf-8")
    assert read_entry(key, tmp_path) is None


def test_entry_keys_must_be_hex_digests(tmp_path: Path) -> None:
    assert read_entry("../escape", tmp_path) is None
    with pytest.raises(ValueError, match="64 lowercase hex"):
        write_entry(CacheEntry("x", "r", "t"), tmp_path)
