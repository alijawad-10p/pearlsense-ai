"""Prompt header and changelog-hash tests (SPEC §9.5, §18.2)."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pytest

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"
PROMPT_FILES = sorted(p for p in PROMPTS_DIR.glob("*.md") if p.name != "CHANGELOG.md")
HEADER = re.compile(
    r"\A---\nname: (?P<name>\w+)\nversion: (?P<version>[\w.-]+)\nstage: (?P<stage>\w+)\n---\n"
)


def _changelog_rows() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for line in (PROMPTS_DIR / "CHANGELOG.md").read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(cells) == 5 and cells[0] not in ("version", "---"):
            rows.append(
                dict(zip(("version", "date", "stage", "reason", "sha256"), cells, strict=True))
            )
    return rows


def test_the_three_prompt_files_exist() -> None:
    assert [p.stem for p in PROMPT_FILES] == ["extraction", "freeform", "schema_repair"]


@pytest.mark.parametrize("path", PROMPT_FILES, ids=lambda p: p.stem)
def test_prompt_has_valid_header(path: Path) -> None:
    match = HEADER.match(path.read_text(encoding="utf-8"))
    assert match is not None, f"{path.name}: missing or malformed header"
    assert match["name"] == path.stem
    assert match["version"].startswith(f"{path.stem}-v")


@pytest.mark.parametrize("path", PROMPT_FILES, ids=lambda p: p.stem)
def test_prompt_hash_matches_latest_changelog_row(path: Path) -> None:
    match = HEADER.match(path.read_text(encoding="utf-8"))
    assert match is not None
    version_rows = [r for r in _changelog_rows() if r["version"] == match["version"]]
    assert version_rows, f"no CHANGELOG row for {match['version']}"
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    assert version_rows[-1]["sha256"] == digest, (
        f"{path.name} changed without a version bump and CHANGELOG row"
    )
