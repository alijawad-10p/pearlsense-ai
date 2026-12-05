"""The 60 training answers (SPEC §14 stage 7, §18.4): Q1 to Q12 for each training bill.

    python training_answers.py [--out eval/training_answers.csv] [--replace]

The answers come from the **validated ground truth** (`tests/ground_truth/train/`), never from a
cached model prediction: each file is validated, loaded as an ``ExtractedBill``, normalized and
answered by the same pure functions as the test batch (``answers.answer_all``). No model call, no
cache, no image.

The file has the Level 2 shape: header ``bill_id,question_id,question,answer``, one row per bill
and question, the question text copied unchanged from the organizer template (SPEC §12: question
text is never taken from code). Bills run in the order of ``TRAIN_BILL_IDS``, Q1 to Q12 each.

A value the ground truth does not hold (null, for example an uncertain slot) is answered by the
SPEC §12.1 "The bill doesn't show ..." wording; no cell is ever empty and nothing is invented.
The file is written by code only, verified by re-reading it, and an existing file is not replaced
unless ``--replace`` is given. Nothing here prints an answer or a bill value.
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from pydantic import ValidationError

from answers import QUESTION_IDS, answer_all
from config import (
    GROUND_TRUTH_TRAIN_DIR,
    SOURCE_DIR,
    TEMPLATES_DIR,
    PearlSenseError,
    TemplateError,
)
from exporter import LEVEL2_FILE, LEVEL2_HEADER, _read_rows
from ground_truth import TRAIN_BILL_IDS, validate_directory
from normalize import normalize
from schemas import ExtractedBill

DEFAULT_OUT = SOURCE_DIR / "eval" / "training_answers.csv"
REQUIRED_ROWS = len(TRAIN_BILL_IDS) * len(QUESTION_IDS)


class TrainingAnswersError(PearlSenseError):
    """The training answers cannot be built or verified."""


def question_texts(templates_dir: Path = TEMPLATES_DIR) -> dict[str, str]:
    """Q1 to Q12 question text from the Level 2 template, one text per question ID.

    Raises ``TemplateError`` when the template is unreadable, lacks a question, or gives two
    different texts for one question ID.
    """
    rows = _read_rows(templates_dir / LEVEL2_FILE, LEVEL2_HEADER)
    texts: dict[str, str] = {}
    for row in rows:
        known = texts.setdefault(row["question_id"], row["question"])
        if known != row["question"]:
            raise TemplateError(f"{LEVEL2_FILE}: {row['question_id']} has two different texts")
    missing = [q for q in QUESTION_IDS if q not in texts]
    if missing:
        raise TemplateError(f"{LEVEL2_FILE}: no question text for {', '.join(missing)}")
    return texts


def load_truth(directory: Path = GROUND_TRUTH_TRAIN_DIR) -> dict[str, ExtractedBill]:
    """The five validated ground-truth bills. Validates every file first."""
    problems = validate_directory(directory)
    if problems:
        raise TrainingAnswersError(
            f"the ground truth is not valid ({len(problems)} problem(s)); first: {problems[0]}"
        )
    loaded: dict[str, ExtractedBill] = {}
    for bill_id in TRAIN_BILL_IDS:
        try:
            loaded[bill_id] = ExtractedBill.model_validate_json(
                (directory / f"{bill_id}.json").read_bytes()
            )
        except (ValidationError, OSError):  # pragma: no cover - validate_directory checked it
            raise TrainingAnswersError(f"{bill_id}: the ground truth does not load") from None
    return loaded


def build_rows(truth: dict[str, ExtractedBill], questions: dict[str, str]) -> list[list[str]]:
    """The 60 rows ``[bill_id, question_id, question, answer]`` in file order. Pure."""
    rows: list[list[str]] = []
    for bill_id in TRAIN_BILL_IDS:
        bill = truth[bill_id]
        result = answer_all(bill, normalize(bill))
        rows += [[bill_id, qid, questions[qid], result[qid]] for qid in QUESTION_IDS]
    return rows


def verify_rows(rows: Sequence[Sequence[str]], questions: dict[str, str]) -> list[str]:
    """Problems with a set of body rows (empty means verified). Never quotes a cell."""
    problems: list[str] = []
    if len(rows) != REQUIRED_ROWS:
        problems.append(f"{len(rows)} rows, {REQUIRED_ROWS} are required")
    expected = [(b, q) for b in TRAIN_BILL_IDS for q in QUESTION_IDS]
    keys = [(r[0], r[1]) if len(r) >= 2 else ("", "") for r in rows]
    if keys != expected:
        problems.append("the bill and question order is not five bills times Q1 to Q12")
    for number, row in enumerate(rows, start=2):
        if len(row) != len(LEVEL2_HEADER) or any(cell.strip() == "" for cell in row):
            problems.append(f"line {number}: a cell is empty or a column is missing")
        elif row[2] != questions.get(row[1]):
            problems.append(f"line {number}: the question differs from the template")
    return problems


def write_file(rows: Sequence[Sequence[str]], path: Path) -> None:
    """Write the header and rows with ``csv.writer`` defaults (UTF-8, inner quotes doubled)."""
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(LEVEL2_HEADER)
        writer.writerows(rows)


def read_file(path: Path) -> list[list[str]]:
    """The body rows of a written file."""
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))
    if not rows or rows[0] != LEVEL2_HEADER:
        raise TrainingAnswersError("the header differs from the Level 2 template")
    return rows[1:]


def publish(
    out: Path,
    *,
    truth_dir: Path = GROUND_TRUTH_TRAIN_DIR,
    templates_dir: Path = TEMPLATES_DIR,
    replace: bool = False,
) -> list[list[str]]:
    """Build, write to a temporary file, verify by re-reading, then move into place.

    Raises ``TrainingAnswersError`` or ``TemplateError``; on any failure nothing is published and
    the temporary file is removed. An existing ``out`` is kept unless ``replace`` is true.
    """
    if out.exists() and not replace:
        raise TrainingAnswersError(f"{out.name} already exists; use --replace to regenerate it")
    questions = question_texts(templates_dir)
    rows = build_rows(load_truth(truth_dir), questions)
    problems = verify_rows(rows, questions)
    if problems:
        raise TrainingAnswersError(f"the built answers do not verify: {problems[0]}")
    out.parent.mkdir(parents=True, exist_ok=True)
    temporary = out.with_name(f".{out.name}.tmp")
    try:
        write_file(rows, temporary)
        reread = read_file(temporary)
        problems = verify_rows(reread, questions)
        if problems or reread != [list(r) for r in rows]:
            raise TrainingAnswersError(
                f"the written file does not verify: {problems[0] if problems else 'it differs'}"
            )
        os.replace(temporary, out)
    finally:
        temporary.unlink(missing_ok=True)
    return rows


def main(
    argv: Sequence[str] | None = None,
    *,
    truth_dir: Path = GROUND_TRUTH_TRAIN_DIR,
    templates_dir: Path = TEMPLATES_DIR,
) -> int:
    parser = argparse.ArgumentParser(
        prog="training_answers.py", description=__doc__.split("\n\n")[0]
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="CSV to write")
    parser.add_argument("--replace", action="store_true", help="replace an existing file")
    args = parser.parse_args(argv)
    try:
        rows = publish(args.out, truth_dir=truth_dir, templates_dir=templates_dir,
                       replace=args.replace)  # fmt: skip
    except PearlSenseError as exc:
        print(f"STOPPED, nothing was written: {exc}", file=sys.stderr)
        return 1
    for bill_id in TRAIN_BILL_IDS:
        count = sum(1 for r in rows if r[0] == bill_id)
        print(f"{bill_id}: {count} answers")
    print(f"{len(rows)} answers from the validated ground truth, verified; wrote {args.out.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
