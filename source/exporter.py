"""Template reading, CSV writing and output verification (SPEC §14).

The organizers' templates define the rows: their order, ``bill_id``, ``question_id`` and
``question`` are copied unchanged, and only the ``json`` and ``answer`` cells are filled. Files are
UTF-8 written with ``csv.writer`` defaults (inner quotes doubled). Nothing is written by hand.
``verify_files`` re-reads the written files and reports problems without ever printing a value.

Publication is all or nothing (``publish_outputs``): both files are written to temporary names in
the output folder, verified, and only then renamed into place. A run first retires any earlier
pair as ``*.stale`` (``retire_stale``), so a failed or interrupted run never leaves an old or
half-written pair that looks current. Other files in the folder are never touched.
"""

from __future__ import annotations

import csv
import json
import os
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pydantic import ValidationError

from answers import QUESTION_IDS, UNREADABLE
from checks import expected_provider
from config import TemplateError
from level1 import dumps_json, failed_bill
from schemas import Level1Bill

if TYPE_CHECKING:  # a type only: reading the templates must not load the pipeline or the SDK
    from pipeline import BillResult

LEVEL1_HEADER = ["bill_id", "json"]
LEVEL2_HEADER = ["bill_id", "question_id", "question", "answer"]
LEVEL1_FILE = "level1.csv"
LEVEL2_FILE = "level2.csv"
#: The required shape of the deliverables (SPEC §14): 10 bills and 12 questions each. Enforced
#: whatever the template files contain.
REQUIRED_LEVEL1_ROWS = 10
REQUIRED_LEVEL2_ROWS = 120


@dataclass(frozen=True)
class Templates:
    """The two template files, row by row."""

    level1: list[dict[str, str]]
    level2: list[dict[str, str]]

    @property
    def bill_ids(self) -> list[str]:
        """Every bill either template names, each once: Level 1 order first, then any more."""
        rows = [*self.level1, *self.level2]
        return list(dict.fromkeys(row["bill_id"] for row in rows))

    def check_shape(
        self, level1_rows: int = REQUIRED_LEVEL1_ROWS, level2_rows: int = REQUIRED_LEVEL2_ROWS
    ) -> None:
        """Raise ``TemplateError`` unless the templates have the required rows and bills."""
        if len(self.level1) != level1_rows or len(self.level2) != level2_rows:
            raise TemplateError(
                f"the templates have {len(self.level1)} Level 1 and {len(self.level2)} Level 2 "
                f"rows; {level1_rows} and {level2_rows} are required"
            )
        if not self.bill_ids:
            raise TemplateError("the templates name no bills")
        if {r["bill_id"] for r in self.level1} != {r["bill_id"] for r in self.level2}:
            raise TemplateError("the two templates do not name the same bills")


def _read_rows(path: Path, header: list[str]) -> list[dict[str, str]]:
    try:
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames != header:
                raise TemplateError(f"{path.name}: the header must be {','.join(header)}")
            rows = list(reader)
    except OSError:
        raise TemplateError(f"template not found or not readable: {path.name}") from None
    if any(None in row or None in row.values() for row in rows):
        raise TemplateError(f"{path.name}: a row has the wrong number of columns")
    return rows


def read_templates(folder: Path) -> Templates:
    """Read both templates, keeping header and row order. Raises ``TemplateError``."""
    level1 = _read_rows(folder / LEVEL1_FILE, LEVEL1_HEADER)
    level2 = _read_rows(folder / LEVEL2_FILE, LEVEL2_HEADER)
    unknown = sorted({r["question_id"] for r in level2} - set(QUESTION_IDS))
    if unknown:
        raise TemplateError(f"{LEVEL2_FILE}: unknown question_id {', '.join(unknown)}")
    return Templates(level1, level2)


def _write(path: Path, header: list[str], rows: Iterable[list[str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def write_files(
    templates: Templates, results: Mapping[str, BillResult], level1_path: Path, level2_path: Path
) -> None:
    """Write both CSVs to the given paths, one row per template row.

    A bill without a result is written as an unreadable bill, so no cell is ever empty.
    """

    def level1_cell(bill_id: str) -> str:
        result = results.get(bill_id)
        level1 = result.level1 if result else failed_bill(expected_provider(bill_id))
        return dumps_json(level1.to_dict())

    def answer_cell(bill_id: str, question_id: str) -> str:
        result = results.get(bill_id)
        return result.answers.get(question_id, UNREADABLE) if result else UNREADABLE

    def level2_row(row: dict[str, str]) -> list[str]:
        bill_id, qid = row["bill_id"], row["question_id"]
        return [bill_id, qid, row["question"], answer_cell(bill_id, qid)]

    _write(
        level1_path,
        LEVEL1_HEADER,
        ([r["bill_id"], level1_cell(r["bill_id"])] for r in templates.level1),
    )
    _write(level2_path, LEVEL2_HEADER, (level2_row(r) for r in templates.level2))


def write_outputs(templates: Templates, results: Mapping[str, BillResult], out_dir: Path) -> None:
    """Write both CSVs straight into ``out_dir`` (no verification: use ``publish_outputs``)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    write_files(templates, results, out_dir / LEVEL1_FILE, out_dir / LEVEL2_FILE)


def _temporary(path: Path) -> Path:
    return path.with_name(f".{path.name}.tmp")


def retire_stale(out_dir: Path) -> None:
    """Move an earlier pair aside as ``*.stale`` and drop leftover temporaries.

    Only the two deliverables and their temporaries are touched; the data is kept, not deleted.
    """
    for name in (LEVEL1_FILE, LEVEL2_FILE):
        path = out_dir / name
        _temporary(path).unlink(missing_ok=True)
        if path.exists():
            os.replace(path, path.with_name(f"{name}.stale"))


def publish_outputs(
    templates: Templates,
    results: Mapping[str, BillResult],
    out_dir: Path,
    *,
    level1_rows: int = REQUIRED_LEVEL1_ROWS,
    level2_rows: int = REQUIRED_LEVEL2_ROWS,
) -> list[str]:
    """Write both files to temporary paths, verify them and publish both, or publish neither.

    Returns the verification problems (nothing is published when there are any). Any ``OSError``
    or interruption removes the temporaries and any file already published, then propagates.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    final1, final2 = out_dir / LEVEL1_FILE, out_dir / LEVEL2_FILE
    temp1, temp2 = _temporary(final1), _temporary(final2)
    try:
        write_files(templates, results, temp1, temp2)
        problems = verify_files(templates, temp1, temp2, level1_rows, level2_rows)
        if problems:
            return problems
        os.replace(temp1, final1)
        try:
            os.replace(temp2, final2)
        except BaseException:
            final1.unlink(missing_ok=True)
            raise
        return []
    finally:
        temp1.unlink(missing_ok=True)
        temp2.unlink(missing_ok=True)


def _read_output(path: Path) -> list[list[str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.reader(handle))


def _json_problem(cell: str) -> str | None:
    """Why ``cell`` is not a canonical Level 1 object, or ``None``. Never quotes the cell."""
    try:
        data: Any = json.loads(cell, parse_float=Decimal, parse_int=Decimal)
    except ValueError:
        return "is not valid JSON"
    if not isinstance(data, dict) or list(data) != list(Level1Bill.model_fields):
        return "does not have exactly the 18 Level 1 keys in order"
    try:
        canonical = dumps_json(Level1Bill.model_validate(data).to_dict())
    except (ValidationError, ValueError, TypeError):
        return "has a value of the wrong type"
    return None if canonical == cell else "is not in the exact canonical form"


def verify_files(
    templates: Templates,
    level1_path: Path,
    level2_path: Path,
    level1_rows: int = REQUIRED_LEVEL1_ROWS,
    level2_rows: int = REQUIRED_LEVEL2_ROWS,
) -> list[str]:
    """Re-read both files and list every problem found (empty means verified)."""
    problems: list[str] = []
    try:
        level1 = _read_output(level1_path)
        level2 = _read_output(level2_path)
    except (OSError, UnicodeDecodeError, csv.Error):
        return ["an output file is missing or unreadable"]
    for name, rows, header, expected, required in (
        (LEVEL1_FILE, level1, LEVEL1_HEADER, templates.level1, level1_rows),
        (LEVEL2_FILE, level2, LEVEL2_HEADER, templates.level2, level2_rows),
    ):
        if not rows or rows[0] != header:
            problems.append(f"{name}: the header differs from the template")
            continue
        body = rows[1:]
        if len(body) != required:
            problems.append(f"{name}: {len(body)} rows, {required} are required")
        if len(body) != len(expected):
            problems.append(f"{name}: {len(body)} rows, the template has {len(expected)}")
        for number, (row, source) in enumerate(zip(body, expected, strict=False), start=2):
            if len(row) != len(header) or any(cell.strip() == "" for cell in row):
                problems.append(f"{name} line {number}: a cell is empty or a column is missing")
                continue
            for index, column in enumerate(header[:-1]):
                if row[index] != source[column]:
                    problems.append(f"{name} line {number}: {column} differs from the template")
    for number, row in enumerate(level1[1:], start=2):
        issue = _json_problem(row[1]) if len(row) == 2 and row[1].strip() else None
        if issue:
            problems.append(f"{LEVEL1_FILE} line {number}: the json cell {issue}")
    per_bill: dict[str, list[str]] = {}
    for row in level2[1:]:
        if len(row) == len(LEVEL2_HEADER):
            per_bill.setdefault(row[0], []).append(row[1])
    for bill_id, ids in per_bill.items():
        if Counter(ids) != Counter(QUESTION_IDS):
            problems.append(
                f"{LEVEL2_FILE}: {bill_id} does not have Q1 to Q12 exactly once "
                "(a question_id is missing, repeated or unknown)"
            )
    level1_bills = {row[0] for row in level1[1:] if row}
    if level1_bills != set(per_bill):
        problems.append("the two files do not name the same bills")
    return problems


def verify_outputs(
    templates: Templates,
    out_dir: Path,
    level1_rows: int = REQUIRED_LEVEL1_ROWS,
    level2_rows: int = REQUIRED_LEVEL2_ROWS,
) -> list[str]:
    """``verify_files`` on the two published files in ``out_dir``."""
    return verify_files(
        templates, out_dir / LEVEL1_FILE, out_dir / LEVEL2_FILE, level1_rows, level2_rows
    )
