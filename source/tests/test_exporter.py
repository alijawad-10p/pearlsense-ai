"""Exporter tests (SPEC §14, §18.2): row order, quoting, nulls, failures and verification."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest
from factories import make_bill

import answers
import exporter
from config import TemplateError
from exporter import LEVEL1_FILE, LEVEL2_FILE, Templates, read_templates
from level1 import dumps_json, project
from normalize import normalize
from pipeline import BillResult, failed_result
from schemas import Level1Bill

QUESTIONS = {
    "Q1": "Is this a net-metered (solar) connection or a standard connection? How did you tell?",
    "Q2": 'Which month, in the last 12 months, had the "highest" units consumed? (e.g. café)',
    "Q3": "How much fuel adjustment am I being charged, and for which month?",
    "Q4": "If I don't pay on time, what late payment surcharges will be added?",
    **{f"Q{n}": f"Question {n}, with a comma" for n in range(5, 13)},
}
BILLS = ["KESC_0002", "IESCO_0003", "LESCO_0001"]


def check(templates: Templates, out: Path) -> list[str]:
    """Verify with the row counts of the three-bill synthetic templates."""
    return exporter.verify_outputs(templates, out, level1_rows=3, level2_rows=36)


def write_templates(folder: Path, bills: list[str] = BILLS) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / LEVEL1_FILE).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["bill_id", "json"])
        writer.writerows([b, ""] for b in bills)
    with (folder / LEVEL2_FILE).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["bill_id", "question_id", "question", "answer"])
        writer.writerows([b, q, text, ""] for b in bills for q, text in QUESTIONS.items())
    return folder


def ok_result(bill_id: str, **fields: object) -> BillResult:
    provider = {"KESC": "KE", "IESCO": "IESCO", "LESCO": "LESCO"}[bill_id.split("_")[0]]
    bill = make_bill(provider=provider, **fields)  # type: ignore[arg-type]
    return BillResult(
        bill_id,
        "ok",
        project(bill, bill.provider),
        answers=answers.answer_all(bill, normalize(bill)),
    )


def written(tmp_path: Path, results: dict[str, BillResult] | None = None) -> tuple[Templates, Path]:
    templates = read_templates(write_templates(tmp_path / "templates"))
    out = tmp_path / "out"
    exporter.write_outputs(templates, results or {b: ok_result(b) for b in BILLS}, out)
    return templates, out


def rows(path: Path) -> list[list[str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.reader(handle))


# ------------------------------------------------------------------ templates


def test_templates_keep_row_order_and_bill_ids(tmp_path: Path) -> None:
    templates = read_templates(write_templates(tmp_path / "t", ["B_1", "A_1", "B_1"]))
    assert [r["bill_id"] for r in templates.level1] == ["B_1", "A_1", "B_1"]
    assert templates.bill_ids == ["B_1", "A_1"]
    assert len(templates.level2) == 36


def test_template_problems_raise_template_error(tmp_path: Path) -> None:
    with pytest.raises(TemplateError, match="not found"):
        read_templates(tmp_path / "missing")
    folder = write_templates(tmp_path / "t")
    (folder / LEVEL1_FILE).write_text("id,json\r\nX,\r\n", encoding="utf-8")
    with pytest.raises(TemplateError, match="header"):
        read_templates(folder)
    folder = write_templates(tmp_path / "u")
    text = (folder / LEVEL2_FILE).read_text(encoding="utf-8").replace(",Q3,", ",Q99,", 1)
    (folder / LEVEL2_FILE).write_text(text, encoding="utf-8")
    with pytest.raises(TemplateError, match="unknown question_id Q99"):
        read_templates(folder)


# ------------------------------------------------------------------ writing


def test_level1_has_the_exact_columns_order_and_canonical_json(tmp_path: Path) -> None:
    templates, out = written(tmp_path)
    table = rows(out / LEVEL1_FILE)
    assert table[0] == ["bill_id", "json"]
    assert [r[0] for r in table[1:]] == BILLS
    first = json.loads(table[1][1], parse_float=json.loads, parse_int=json.loads)
    assert list(first) == list(Level1Bill.model_fields) and len(first) == 18
    assert table[1][1].startswith('{"provider":"KE","tariff":null,')
    assert '"charges":[]' in table[1][1] and '"taxes":[]' in table[1][1]
    assert check(templates, out) == []


def test_level2_has_twelve_questions_per_bill_with_unchanged_wording(tmp_path: Path) -> None:
    templates, out = written(tmp_path)
    table = rows(out / LEVEL2_FILE)
    assert table[0] == ["bill_id", "question_id", "question", "answer"]
    assert len(table) == 1 + 3 * 12
    assert [(r[0], r[1]) for r in table[1:]] == [
        (r["bill_id"], r["question_id"]) for r in templates.level2
    ]
    assert [r[2] for r in table[1:13]] == list(QUESTIONS.values())
    assert all(r[3].strip() for r in table[1:])
    assert check(templates, out) == []


def test_quoting_utf8_and_line_endings(tmp_path: Path) -> None:
    results = {b: ok_result(b) for b in BILLS}
    results["KESC_0002"].answers["Q1"] = 'He said "yes", then\nleft — naïve, 100%'
    templates, out = written(tmp_path, results)
    raw = (out / LEVEL1_FILE).read_bytes()
    assert (
        b'""provider"":""KE""' in raw
        and raw.count(b"\r\n") == 4
        and b"\n" not in raw.replace(b"\r\n", b"")
    )
    level2 = (out / LEVEL2_FILE).read_text(encoding="utf-8")
    assert (
        '"Which month, in the last 12 months, had the ""highest"" units consumed? (e.g. café)"'
        in level2
    )
    assert rows(out / LEVEL2_FILE)[1][3] == 'He said "yes", then\nleft — naïve, 100%'
    assert check(templates, out) == []


def test_amounts_keep_their_exact_digits_and_nulls_stay_null(tmp_path: Path) -> None:
    result = ok_result(
        "IESCO_0003", units_consumed="1243", current_bill="1678.50", arrears="-0.41", tariff=None
    )
    _, out = written(tmp_path, {**{b: ok_result(b) for b in BILLS}, "IESCO_0003": result})
    cell = rows(out / LEVEL1_FILE)[2][1]
    assert '"units_consumed":1243,' in cell and '"current_bill":1678.50,' in cell
    assert (
        '"arrears":-0.41,' in cell and '"tariff":null,' in cell and '"bill_month":"2026-09"' in cell
    )


def test_failed_and_missing_bills_still_get_complete_rows(tmp_path: Path) -> None:
    results = {"KESC_0002": ok_result("KESC_0002"), "IESCO_0003": failed_result("IESCO_0003", "x")}
    templates, out = written(tmp_path, results)  # LESCO_0001 has no result at all
    table = rows(out / LEVEL1_FILE)
    failed = json.loads(table[2][1])
    assert list(failed) == list(Level1Bill.model_fields)
    assert (
        failed["provider"] == "IESCO"
        and failed["charges"] == []
        and failed["units_consumed"] is None
    )
    assert json.loads(table[3][1])["provider"] == "LESCO"
    level2 = rows(out / LEVEL2_FILE)
    unreadable = [r for r in level2[1:] if r[0] in ("IESCO_0003", "LESCO_0001")]
    assert len(unreadable) == 24 and all(r[3] == answers.UNREADABLE for r in unreadable)
    assert check(templates, out) == []


def test_output_follows_the_template_not_the_result_order(tmp_path: Path) -> None:
    results = {b: ok_result(b) for b in reversed(BILLS)}
    _, out = written(tmp_path, results)
    assert [r[0] for r in rows(out / LEVEL1_FILE)[1:]] == BILLS


def test_repeated_bill_rows_follow_the_template(tmp_path: Path) -> None:
    templates = read_templates(write_templates(tmp_path / "t", ["IESCO_0003", "IESCO_0003"]))
    exporter.write_outputs(templates, {"IESCO_0003": ok_result("IESCO_0003")}, tmp_path / "o")
    assert len(rows(tmp_path / "o" / LEVEL1_FILE)) == 3


# ------------------------------------------------------------------ verification


def mutate(path: Path, change: object) -> None:
    table = rows(path)
    change(table)  # type: ignore[operator]
    with path.open("w", encoding="utf-8", newline="") as handle:
        csv.writer(handle).writerows(table)


def test_verification_catches_a_reordered_row(tmp_path: Path) -> None:
    templates, out = written(tmp_path)
    mutate(out / LEVEL1_FILE, lambda t: t.insert(1, t.pop(2)))
    assert any("bill_id differs" in p for p in check(templates, out))
    mutate(out / LEVEL2_FILE, lambda t: t.insert(1, t.pop(2)))
    assert any("question_id differs" in p for p in check(templates, out))


def test_verification_catches_an_empty_cell(tmp_path: Path) -> None:
    templates, out = written(tmp_path)
    mutate(out / LEVEL2_FILE, lambda t: t[5].__setitem__(3, " "))
    assert any("a cell is empty" in p for p in check(templates, out))
    mutate(out / LEVEL1_FILE, lambda t: t[1].__setitem__(1, ""))
    assert any(f"{LEVEL1_FILE} line 2: a cell is empty" in p for p in check(templates, out))


def test_verification_catches_an_altered_question(tmp_path: Path) -> None:
    templates, out = written(tmp_path)
    mutate(out / LEVEL2_FILE, lambda t: t[3].__setitem__(2, t[3][2].rstrip("?") + " ?"))
    assert any("question differs" in p for p in check(templates, out))


def test_verification_catches_wrong_json_key_order_types_and_form(tmp_path: Path) -> None:
    templates, out = written(tmp_path)
    good = rows(out / LEVEL1_FILE)[1][1]
    swapped = json.dumps(dict(reversed(list(json.loads(good).items()))))
    wrong_type = good.replace('"provider":"KE"', '"provider":5')
    spaced = good.replace(",", ", ", 1)
    for cell, expected in [
        (swapped, "18 Level 1 keys in order"),
        (wrong_type, "wrong type"),
        (spaced, "canonical form"),
        ("{not json", "not valid JSON"),
        ("[]", "18 Level 1 keys in order"),
    ]:
        mutate(out / LEVEL1_FILE, lambda t, c=cell: t[1].__setitem__(1, c))
        problems = check(templates, out)
        assert any(expected in p for p in problems), (expected, problems)
        assert not any("SECRET" in p for p in problems)
        mutate(out / LEVEL1_FILE, lambda t: t[1].__setitem__(1, good))
    assert check(templates, out) == []


def test_verification_catches_header_row_count_and_missing_questions(tmp_path: Path) -> None:
    templates, out = written(tmp_path)
    mutate(out / LEVEL1_FILE, lambda t: t.__setitem__(0, ["bill", "json"]))
    assert any("header differs" in p for p in check(templates, out))
    templates, out = written(tmp_path / "again")
    mutate(out / LEVEL2_FILE, lambda t: t.pop())
    assert any("rows, the template has" in p for p in check(templates, out))
    templates, out = written(tmp_path / "third")
    mutate(out / LEVEL2_FILE, lambda t: t[2].__setitem__(1, "Q1"))
    assert any("does not have Q1 to Q12 exactly once" in p for p in check(templates, out))


def test_verification_reports_missing_files_without_raising(tmp_path: Path) -> None:
    templates = read_templates(write_templates(tmp_path / "t"))
    assert check(templates, tmp_path / "nothing") == ["an output file is missing or unreadable"]


def test_dumps_json_agrees_with_the_written_cell(tmp_path: Path) -> None:
    result = ok_result("IESCO_0003", current_bill="10")
    _, out = written(tmp_path, {**{b: ok_result(b) for b in BILLS}, "IESCO_0003": result})
    assert rows(out / LEVEL1_FILE)[2][1] == dumps_json(result.level1.to_dict())
