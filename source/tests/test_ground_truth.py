"""Ground-truth template and validator tests (SPEC §18.3). Synthetic values only."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from factories import blank_data

import ground_truth
from ground_truth import DRAFT_KEY, TRAIN_BILL_IDS, build_template, validate_file
from schemas import ExtractedBill, PrintedTotals


def write(path: Path, data: Any) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def complete(provider: str = "IESCO", **changes: Any) -> dict[str, Any]:
    return {**blank_data(provider), **changes}


# ------------------------------------------------------------------ template


def test_template_has_every_schema_field_in_order_and_no_values() -> None:
    template = build_template()
    assert list(template) == [DRAFT_KEY, *ExtractedBill.model_fields]
    body = {k: v for k, v in template.items() if k != DRAFT_KEY}
    assert all(v in (None, []) or isinstance(v, dict) for v in body.values())
    assert body["registers"] == [] and body["notes"] == [] and body["net_metering_evidence"] == []
    assert body["provider"] is None and body["bill_month"] is None
    assert set(body["printed_totals"].values()) == {None}
    assert list(body["printed_totals"]) == list(PrintedTotals.model_fields)
    assert body["fuel_adjustment"] is None


def test_draft_block_says_incomplete_and_lists_shapes_and_allowed_values() -> None:
    draft = build_template()[DRAFT_KEY]
    assert "INCOMPLETE DRAFT" in draft["status"]
    assert set(draft["row_shapes"]) == {
        "registers", "charges", "taxes", "late_tiers", "fuel_adjustment", "history",
        "payment_history",
    }  # fmt: skip
    assert draft["row_shapes"]["history"]["payment_cell"] is None
    allowed = draft["allowed_values"]
    assert allowed["provider"] == ["KE", "LESCO", "IESCO"]
    assert allowed["history[].payment_cell"] == ["amount", "blank", "unreadable"]
    assert allowed["late_tiers[].window"] == ["until", "between", "after"]
    assert "urdu_fpa_note_present" in allowed["notes[]"]


def test_generated_template_is_incomplete_and_never_validates(tmp_path: Path) -> None:
    path = write(tmp_path / "IESCO_0004.json", build_template())
    problems = validate_file(path)
    assert any("incomplete draft" in p for p in problems)
    without_marker = {k: v for k, v in build_template().items() if k != DRAFT_KEY}
    problems = validate_file(write(path, without_marker))
    assert any("provider" in p for p in problems) and any("bill_month" in p for p in problems)


# ------------------------------------------------------------------ init


def test_init_writes_five_templates_and_never_overwrites(tmp_path: Path) -> None:
    lines = ground_truth.write_templates(tmp_path / "gt")
    assert [p.name for p in sorted((tmp_path / "gt").iterdir())] == [
        f"{b}.json" for b in sorted(TRAIN_BILL_IDS)
    ]
    assert all("incomplete template written" in line for line in lines)
    kept = tmp_path / "gt" / "KESC_0004.json"
    kept.write_text('{"mine": 1}', encoding="utf-8")
    lines = ground_truth.write_templates(tmp_path / "gt")
    assert kept.read_text(encoding="utf-8") == '{"mine": 1}'
    assert all("left unchanged" in line for line in lines)


def test_written_template_parses_back_to_the_template(tmp_path: Path) -> None:
    ground_truth.write_templates(tmp_path)
    assert (
        json.loads((tmp_path / "LESCO_0006.json").read_text(encoding="utf-8")) == build_template()
    )


# ------------------------------------------------------------------ validation


def test_a_completed_file_passes(tmp_path: Path) -> None:
    data = complete(
        units_consumed="158",
        history=[
            {"label": "Aug", "units": "10", "bill": "100", "payment_cell": "amount",
             "payment": "0", "status": None},
            {"label": "Jul", "units": None, "bill": None, "payment_cell": "blank",
             "payment": None, "status": "EX"},
        ],
        notes=["low_resolution"],
    )  # fmt: skip
    assert validate_file(write(tmp_path / "IESCO_0004.json", data)) == []


def test_the_draft_block_blocks_an_otherwise_valid_file(tmp_path: Path) -> None:
    data = {DRAFT_KEY: {"status": "x"}, **complete()}
    problems = validate_file(write(tmp_path / "IESCO_0004.json", data))
    assert len(problems) == 1 and "incomplete draft" in problems[0]


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"units_consumed": 158}, "units_consumed"),  # a JSON number, not a digit string
        ({"units_consumed": 158.5}, "units_consumed"),
        ({"current_bill": "1,234"}, "current_bill"),
        ({"bill_month": "2026-13"}, "bill_month"),
        ({"due_date": "2026-02-30"}, "due_date"),
        ({"provider": "WAPDA"}, "provider"),
        ({"surprise": "x"}, "surprise"),
        ({"charges": [{"type": "energy", "label": "E", "amount": "5", "units": None}]}, "rate"),
        ({"notes": ["not_a_note"]}, "notes"),
        (
            {"history": [{"label": "Aug", "units": None, "bill": None,
                          "payment_cell": "blank", "payment": "5", "status": None}]},
            "payment must be set exactly when",
        ),
    ],
)  # fmt: skip
def test_strict_field_and_type_validation(
    tmp_path: Path, change: dict[str, Any], expected: str
) -> None:
    problems = validate_file(write(tmp_path / "IESCO_0004.json", complete(**change)))
    assert problems and any(expected in p for p in problems), problems


def test_a_missing_key_is_reported(tmp_path: Path) -> None:
    data = complete()
    del data["arrears"]
    assert any("arrears" in p for p in validate_file(write(tmp_path / "IESCO_0004.json", data)))


def test_unreadable_and_malformed_files(tmp_path: Path) -> None:
    assert "missing or unreadable" in validate_file(tmp_path / "IESCO_0004.json")[0]
    bad = tmp_path / "IESCO_0004.json"
    bad.write_text("{not json", encoding="utf-8")
    assert "not valid JSON" in validate_file(bad)[0]
    assert "one JSON object" in validate_file(write(bad, []))[0]
    bad.write_text('{"provider": "IESCO", "provider": "KE"}', encoding="utf-8")
    assert "duplicate key" in validate_file(bad)[0]


def test_provider_must_match_the_bill_id_prefix(tmp_path: Path) -> None:
    path = write(tmp_path / "KESC_0004.json", complete("IESCO"))
    assert any("does not match the KE prefix" in p for p in validate_file(path))
    assert validate_file(write(path, complete("KE"))) == []


def test_problems_never_quote_a_value(tmp_path: Path) -> None:
    canary = "CANARY-9876.54"
    data = complete(current_bill=canary, tariff=canary, due_date=canary)
    problems = validate_file(write(tmp_path / "IESCO_0004.json", data))
    assert problems and not any(canary in p for p in problems)


# ------------------------------------------------------------------ directory and command line


def test_directory_validation_reports_missing_and_unexpected_files(tmp_path: Path) -> None:
    write(tmp_path / "IESCO_0004.json", complete())
    write(tmp_path / "OTHER_0001.json", complete())
    problems = ground_truth.validate_directory(tmp_path)
    assert sum("not drafted yet" in p for p in problems) == 4
    assert any("OTHER_0001.json: not one of the training bills" in p for p in problems)
    assert not any(p.startswith("IESCO_0004.json") for p in problems)


def test_command_line_init_then_validate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert ground_truth.main(["--init"], directory=tmp_path) == 0
    assert ground_truth.main(["--validate"], directory=tmp_path) == 1
    assert "0 of 5 files valid" in capsys.readouterr().out
    for bill_id in TRAIN_BILL_IDS:
        provider = {"IESCO": "IESCO", "KESC": "KE", "LESCO": "LESCO"}[bill_id.split("_")[0]]
        write(tmp_path / f"{bill_id}.json", complete(provider))
    assert ground_truth.main(["--validate"], directory=tmp_path) == 0
    assert "5 of 5 files valid, 0 problem(s)" in capsys.readouterr().out
