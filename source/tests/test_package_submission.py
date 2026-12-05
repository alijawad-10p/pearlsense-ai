"""The submission packaging checks (scripts/package_submission.py): each failure is caught."""

from __future__ import annotations

import csv
import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "package_submission.py"


@pytest.fixture(scope="module")
def pkg() -> ModuleType:
    spec = importlib.util.spec_from_file_location("package_submission", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _write(path: Path, header: list[str], rows: list[list[str]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


@pytest.fixture
def folders(pkg: ModuleType, tmp_path: Path) -> tuple[Path, Path]:
    templates, output = tmp_path / "t", tmp_path / "o"
    templates.mkdir()
    output.mkdir()
    ids = [f"B_{n:04d}" for n in range(10)]
    _write(templates / "level1.csv", pkg.LEVEL1_HEADER, [[i, ""] for i in ids])
    _write(
        templates / "level2.csv",
        pkg.LEVEL2_HEADER,
        [[i, q, "?", ""] for i in ids for q in pkg.QUESTION_IDS],
    )
    keys = dict.fromkeys(pkg.LEVEL1_KEYS)
    _write(output / "level1.csv", pkg.LEVEL1_HEADER, [[i, json.dumps(keys)] for i in ids])
    _write(
        output / "level2.csv",
        pkg.LEVEL2_HEADER,
        [[i, q, "?", "an answer"] for i in ids for q in pkg.QUESTION_IDS],
    )
    return templates, output


def test_good_output_passes(pkg: ModuleType, folders: tuple[Path, Path]) -> None:
    templates, output = folders
    assert pkg.check_output(output, templates) == []


def test_wrong_header_rows_ids_and_json_are_caught(
    pkg: ModuleType, folders: tuple[Path, Path]
) -> None:
    templates, output = folders
    _write(output / "level1.csv", ["id", "json"], [["B_0001", "{bad"]])
    found = " ".join(pkg.check_output(output, templates))
    assert "header" in found and "1 rows, expected 10" in found
    assert "bill ids differ" in found and "not valid" in found


def test_missing_keys_and_empty_answers_are_caught(
    pkg: ModuleType, folders: tuple[Path, Path]
) -> None:
    templates, output = folders
    ids = [f"B_{n:04d}" for n in range(10)]
    _write(output / "level1.csv", pkg.LEVEL1_HEADER, [[i, '{"provider": "X"}'] for i in ids])
    _write(
        output / "level2.csv",
        pkg.LEVEL2_HEADER,
        [[i, q, "?", ""] for i in ids for q in pkg.QUESTION_IDS],
    )
    found = " ".join(pkg.check_output(output, templates))
    assert "18 expected" in found and "empty answers" in found


def test_api_keys_models_and_test_ids_are_caught(
    pkg: ModuleType, folders: tuple[Path, Path], tmp_path: Path
) -> None:
    templates, _ = folders
    root = tmp_path / "r"
    root.mkdir()
    (root / "a.py").write_text('KEY = "AIza' + "x" * 35 + '"\nBILL = "B_0003"\n')
    (root / ".env.example").write_text("MODEL_NAME=gemini-9-ultra\n")
    (root / "config.py").write_text('X = "gemini-9-flash"\n')
    found = " ".join(pkg.check_files(["a.py", ".env.example", "config.py"], root, templates))
    assert "API key" in found and "not an allowed model" in found
    assert "gemini-9-flash is not allowed" in found and "test bill id" in found


def test_clean_files_pass_and_answers_in_code_are_caught(
    pkg: ModuleType, folders: tuple[Path, Path], tmp_path: Path
) -> None:
    templates, output = folders
    root = tmp_path / "r2"
    root.mkdir()
    (root / "ok.py").write_text("x = 1\n")
    (root / ".env.example").write_text("MODEL_NAME=gemini-3.5-flash\n")
    assert pkg.check_files(["ok.py", ".env.example"], root, templates) == []
    _write(
        output / "level2.csv",
        pkg.LEVEL2_HEADER,
        [["B_0000", "Q1", "?", "A long hard-coded answer text here"]],
    )
    (root / "bad.py").write_text('A = "A long hard-coded answer text here"\n')
    assert pkg.check_answers_not_in_code(["ok.py", "bad.py"], output, root) == [
        "bad.py: contains a Level 2 answer verbatim"
    ]


def test_build_contains_only_the_two_csvs_and_given_files(
    pkg: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import zipfile

    out, repo = tmp_path / "o", tmp_path / "repo"
    (repo / "source").mkdir(parents=True)
    out.mkdir()
    for name in ("level1.csv", "level2.csv"):
        (out / name).write_text("x\n")
    (repo / "source" / "a.py").write_text("x = 1\n")
    monkeypatch.setattr(pkg, "OUTPUT", out)
    monkeypatch.setattr(pkg, "REPO", repo)
    monkeypatch.setattr(pkg, "DEMO", repo / "demo")
    target = pkg.build(["source/a.py"], tmp_path / "dist" / "s.zip")
    names = sorted(zipfile.ZipFile(target).namelist())
    assert names == ["output/level1.csv", "output/level2.csv", "source/a.py"]
