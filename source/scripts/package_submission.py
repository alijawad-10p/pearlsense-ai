"""Build and check ``dist/submission.zip`` (output CSVs, tracked source files, optional demo).

``python source/scripts/package_submission.py --check`` (from the repository root) runs every
check and writes nothing.
Without ``--check`` the zip is written only when every check passes. Standard library only.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent  # source/scripts/ -> repository root
SOURCE = REPO / "source"
OUTPUT = REPO / "output"
DEMO = REPO / "demo"
DIST = REPO / "dist" / "submission.zip"
TEMPLATES = SOURCE / "data" / "templates"

FINAL_MODEL = "gemini-3.5-flash-lite"
ALLOWED_MODELS = (
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash",
    "gemini-3.1-flash-lite",
)
LEVEL1_HEADER = ["bill_id", "json"]
LEVEL2_HEADER = ["bill_id", "question_id", "question", "answer"]
LEVEL1_KEYS = [
    "provider", "tariff", "sanctioned_load_kw", "bill_month", "reading_date", "issue_date",
    "due_date", "previous_reading", "current_reading", "units_consumed", "charges",
    "total_charges", "taxes", "total_taxes", "current_bill", "arrears",
    "payable_within_due_date", "payable_after_due_date",
]  # fmt: skip
QUESTION_IDS = [f"Q{n}" for n in range(1, 13)]
ROWS = (10, 120)

KEY_PATTERNS = (
    re.compile(r"AIza[0-9A-Za-z_\-]{30,}"),
    re.compile(r"(?i)\bGEMINI_API_KEY\s*=\s*(?!your-api-key-here|\s*$|<|\")\S{12,}"),
)
MODEL_ASSIGN = re.compile(r"(?m)^\s*MODEL_NAME\s*=\s*(\S*)")
MODEL_NAME = re.compile(r"\bgemini-\d[\w.\-]*")
TEXT_SUFFIXES = {".py", ".md", ".txt", ".toml", ".css", ".json", ".csv", ".example", ".cfg", ""}
SKIP_PREFIXES = ("source/tests/", "source/trajectory/", "source/eval/", "source/scripts/")


def _read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        return list(reader.fieldnames or []), list(reader)


def check_output(output: Path = OUTPUT, templates: Path = TEMPLATES) -> list[str]:
    """Problems with the two CSVs: headers, bill ids, row counts, JSON and keys."""
    problems: list[str] = []
    for name, header, count in (
        ("level1.csv", LEVEL1_HEADER, ROWS[0]),
        ("level2.csv", LEVEL2_HEADER, ROWS[1]),
    ):
        if not (output / name).is_file():
            problems.append(f"{name}: missing")
            continue
        got, rows = _read_csv(output / name)
        want_ids = [r["bill_id"] for r in _read_csv(templates / name)[1]]
        if got != header:
            problems.append(f"{name}: header is {got}, expected {header}")
        if len(rows) != count:
            problems.append(f"{name}: {len(rows)} rows, expected {count}")
        ids = [r.get("bill_id", "") for r in rows]
        if sorted(set(ids)) != sorted(set(want_ids)):
            problems.append(f"{name}: bill ids differ from the templates")
        if name == "level1.csv":
            for row in rows:
                try:
                    data = json.loads(row["json"])
                except (json.JSONDecodeError, TypeError):
                    problems.append(f"level1.csv {row.get('bill_id')}: json is not valid")
                    continue
                if not isinstance(data, dict) or list(data) != LEVEL1_KEYS:
                    problems.append(
                        f"level1.csv {row.get('bill_id')}: keys are not the 18 expected, in order"
                    )
        else:
            for bill in sorted(set(ids)):
                found = [r["question_id"] for r in rows if r["bill_id"] == bill]
                if found != QUESTION_IDS:
                    problems.append(f"level2.csv {bill}: questions are {found}")
            blanks = sum(not r["answer"].strip() for r in rows)
            if blanks:
                problems.append(f"level2.csv: {blanks} empty answers")
    return problems


def _git(*args: str) -> list[str]:
    done = subprocess.run(["git", *args], cwd=REPO, check=True, capture_output=True, text=True)
    return [line for line in done.stdout.split("\0") if line]


def tracked_source() -> list[str]:
    """Git-tracked files under ``source/``; nothing ignored or untracked is ever included."""
    return sorted(f for f in _git("ls-files", "-z", "source") if (REPO / f).is_file())


def untracked_source() -> list[str]:
    """Files under ``source/`` that are neither tracked nor ignored: they would be left out."""
    return sorted(_git("ls-files", "-z", "--others", "--exclude-standard", "source"))


def check_files(files: list[str], root: Path = REPO, templates: Path = TEMPLATES) -> list[str]:
    """Problems in the packaged text: API keys, non-allowed models, hard-coded bill data."""
    problems: list[str] = []
    test_ids = {r["bill_id"] for r in _read_csv(templates / "level1.csv")[1]}
    for rel in files:
        path = root / rel
        if path.suffix not in TEXT_SUFFIXES or path.stat().st_size > 2_000_000:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for pattern in KEY_PATTERNS:
            if pattern.search(text):
                problems.append(f"{rel}: looks like an API key")
        if rel.startswith(SKIP_PREFIXES) or path.suffix == ".md":
            continue  # tests, records, reports and docs are not scanned for model names
        for match in MODEL_ASSIGN.finditer(text):
            if match.group(1) and match.group(1) not in ALLOWED_MODELS:
                problems.append(f"{rel}: MODEL_NAME={match.group(1)} is not an allowed model")
        if path.suffix in (".py", ".toml") or path.name == ".env.example":
            for name in sorted(set(MODEL_NAME.findall(text))):
                if name.rstrip(".,;:)`") not in ALLOWED_MODELS:
                    problems.append(f"{rel}: model name {name} is not allowed")
        if path.suffix == ".py" and any(i in text for i in test_ids):
            problems.append(f"{rel}: names a test bill id (hard-coded data?)")
    return problems


def check_answers_not_in_code(
    files: list[str], output: Path = OUTPUT, root: Path = REPO
) -> list[str]:
    """Problems when a long Level 2 answer from the CSV appears verbatim in program code."""
    path = output / "level2.csv"
    if not path.is_file():
        return []
    answers = {r["answer"].strip() for r in _read_csv(path)[1] if len(r["answer"].strip()) >= 25}
    problems: list[str] = []
    for rel in files:
        if rel.endswith(".py") and not rel.startswith(SKIP_PREFIXES):
            text = (root / rel).read_text(encoding="utf-8")
            problems += [f"{rel}: contains a Level 2 answer verbatim" for a in answers if a in text]
    return sorted(set(problems))


def check_final_model(root: Path = REPO) -> list[str]:
    """The final model is the default in ``config.py``, ``.env.example`` and the README."""
    problems: list[str] = []
    config = (root / "source" / "config.py").read_text(encoding="utf-8")
    if f'DEFAULT_MODEL = "{FINAL_MODEL}"' not in config:
        problems.append(f"source/config.py: DEFAULT_MODEL is not {FINAL_MODEL}")
    example = (root / "source" / ".env.example").read_text(encoding="utf-8")
    if f"MODEL_NAME={FINAL_MODEL}" not in example:
        problems.append(f"source/.env.example: MODEL_NAME is not {FINAL_MODEL}")
    readme = (root / "source" / "README.md").read_text(encoding="utf-8")
    if FINAL_MODEL not in readme or "final model" not in readme:
        problems.append(f"source/README.md: does not name {FINAL_MODEL} as the final model")
    return problems


def collect() -> tuple[list[str], list[str]]:
    """``(source files, problems)`` for the whole submission."""
    files = tracked_source()
    problems = check_output() + check_final_model()
    problems += [f"not tracked by git, would be left out: {f}" for f in untracked_source()]
    problems += check_files(files)
    problems += check_answers_not_in_code(files)
    return files, problems


def build(files: list[str], target: Path = DIST) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in ("level1.csv", "level2.csv"):
            zf.write(OUTPUT / name, f"output/{name}")
        for rel in files:
            zf.write(REPO / rel, rel)
        if DEMO.is_dir():
            for path in sorted(DEMO.rglob("*")):
                if path.is_file() and not path.name.startswith("."):
                    zf.write(path, path.relative_to(REPO).as_posix())
    target.write_bytes(buffer.getvalue())
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="run the checks only; write nothing")
    args = parser.parse_args(argv)
    files, problems = collect()
    print(f"source files (git-tracked): {len(files)}")
    print(
        f"demo present: {DEMO.is_dir() and any(not p.name.startswith('.') for p in DEMO.iterdir())}"
    )
    for problem in problems:
        print(f"FAIL {problem}")
    if problems:
        print(f"{len(problems)} problem(s); nothing written")
        return 1
    print("all checks passed")
    if not args.check:
        print(f"wrote {build(files).relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
