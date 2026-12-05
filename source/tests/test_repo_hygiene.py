"""Repository hygiene tests (SPEC §17). Skipped outside a Git checkout.

They inspect what `git add -A` would add (tracked, or untracked and not ignored), so
they protect the first commit as well as later ones.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent.parent

pytestmark = pytest.mark.skipif(
    shutil.which("git") is None or not (REPO / ".git").exists(),
    reason="not a Git checkout",
)


def _git(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(REPO), *args], capture_output=True, text=True, check=check
    )


def _candidates() -> list[str]:
    """Every file `git add -A` would add: tracked, plus untracked and not ignored."""
    out = _git("ls-files", "-z", "--cached", "--others", "--exclude-standard").stdout
    return [p for p in out.split("\0") if p]


def test_no_env_file_would_be_committed() -> None:
    bad = [p for p in _candidates() if Path(p).name == ".env" or Path(p).name.startswith(".env.")]
    assert [p for p in bad if Path(p).name != ".env.example"] == []


@pytest.mark.parametrize(
    "prefix",
    ["source/data/challenge/", "source/logs/", "source/.cache/", "source/.masked/"],
)
def test_no_private_path_would_be_committed(prefix: str) -> None:
    assert [p for p in _candidates() if p.startswith(prefix)] == []


def test_challenge_folder_would_not_be_committed() -> None:
    assert [p for p in _candidates() if p.startswith("Challenge")] == []


def test_images_only_in_fixtures_and_screenshots_would_be_committed() -> None:
    allowed = ("source/tests/fixtures/", "source/eval/ui/screenshots/")
    images = [p for p in _candidates() if p.lower().endswith((".png", ".jpg", ".jpeg"))]
    assert [p for p in images if not p.startswith(allowed)] == []


@pytest.mark.parametrize(
    "path",
    [
        "Challenge - 001/train/bills/example.png",
        "source/data/challenge/test/bills/example.png",
        "source/.masked/example.png",
        "source/logs/llm_calls.jsonl",
        "source/logs/dev_raw/raw.jsonl",
        "source/.cache/entry.json",
        ".env",
        "source/.env",
        "source/nested/.env",
        "source/.env.local",
        "source/.streamlit/secrets.toml",
        "source/.venv/bin/python",
        "venv/bin/python",
        "source/__pycache__/x.pyc",
        "source/.pytest_cache/x",
        "source/.mypy_cache/x",
        "source/.ruff_cache/x",
        "demo/raw/take1.mp4",
    ],
)
def test_private_paths_are_ignored(path: str) -> None:
    assert _git("check-ignore", "-q", path, check=False).returncode == 0, path


@pytest.mark.parametrize(
    "path",
    [
        "source/docs/SPEC.md",
        "source/docs/IMPLEMENTATION_PROMPT.md",
        "README.md",
        "source/.env.example",
        "source/app.py",
        "source/tests/test_x.py",
        "source/tests/fixtures/example.png",
        "source/eval/ui/screenshots/example.png",
        "source/trajectory/INDEX.md",
        "source/trajectory/api/calls.jsonl",
        "source/trajectory/coding-agent/stage-00/prompt.md",
        "source/data/templates/level1.csv",
        "source/data/redaction.json",
        "source/prompts/extraction.md",
        "output/level1.csv",
        "output/level2.csv",
        "demo/demo.mp4",
    ],
)
def test_project_files_are_not_ignored(path: str) -> None:
    assert _git("check-ignore", "-q", path, check=False).returncode == 1, path
