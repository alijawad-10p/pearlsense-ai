"""The committed organizer templates have the shape the spec expects (SPEC §2.1)."""

from __future__ import annotations

import csv
import hashlib
from pathlib import Path

import pytest

from config import TEMPLATES_DIR

SHAPES = {
    "level1.csv": (["bill_id", "json"], 10),
    "level2.csv": (["bill_id", "question_id", "question", "answer"], 120),
}
# SHA-256 of the organizer templates as copied in stage 0 (also recorded in source/README.md).
SHA256 = {
    "level1.csv": "60e35aa8b4f40c907b2f315026fe27d24996c67214f1fe5cd431996eacf1c314",
    "level2.csv": "81a3c770561452d9a1fe5587c9538fafe13ea4b1a9d2ab874ff4c66a260607ec",
}


@pytest.mark.parametrize("name", sorted(SHAPES))
def test_template_header_and_row_count(name: str) -> None:
    header, count = SHAPES[name]
    with (TEMPLATES_DIR / name).open(encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))
    assert rows[0] == header
    assert len(rows) - 1 == count


@pytest.mark.parametrize("name", sorted(SHA256))
def test_template_is_unchanged_since_stage_0(name: str) -> None:
    digest = hashlib.sha256(Path(TEMPLATES_DIR / name).read_bytes()).hexdigest()
    assert digest == SHA256[name]
