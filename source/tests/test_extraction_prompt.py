"""Extraction prompt and schema integration tests (SPEC §9.2, §9.5, §18.2). No network."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any, get_args

import pytest

import schemas
from gemini_client import load_prompt
from schemas import ExtractedBill, PrintedTotals, gemini_response_schema

PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "extraction.md"
CHANGELOG = PROMPT_PATH.with_name("CHANGELOG.md")


@pytest.fixture(scope="module")
def text() -> str:
    return load_prompt(PROMPT_PATH).text


def test_prompt_loads_with_the_v1_header_and_a_matching_hash() -> None:
    prompt = load_prompt(PROMPT_PATH)
    assert (prompt.name, prompt.version) == ("extraction", "extraction-v1")
    assert prompt.sha256 == hashlib.sha256(PROMPT_PATH.read_bytes()).hexdigest()
    rows = [
        ln
        for ln in CHANGELOG.read_text(encoding="utf-8").splitlines()
        if ln.startswith("| extraction-v1 |")
    ]
    assert len(rows) == 1 and prompt.sha256 in rows[0]


@pytest.mark.parametrize(
    ("label", "digest"),
    [
        ("extraction-v1-draft", "b142c491c4b1fbaf02f9f78b8a8a753876675d30de3599e7a19f69082fa0730a"),
        (
            "extraction-v1-draft-2",
            "59ff4fb2930963a37552bf695697575edef2f1d58292b786c99a023f25ca695d",
        ),
    ],
)
def test_superseded_pre_request_drafts_are_recorded_and_unused(label: str, digest: str) -> None:
    """Earlier drafts keep their hash on record, marked superseded; neither is the live file."""
    rows = [
        ln
        for ln in CHANGELOG.read_text(encoding="utf-8").splitlines()
        if ln.startswith(f"| {label} |")
    ]
    assert len(rows) == 1 and digest in rows[0] and "SUPERSEDED" in rows[0]
    assert load_prompt(PROMPT_PATH).sha256 != digest


def test_the_prompt_body_is_what_gets_sent_without_the_header() -> None:
    body = load_prompt(PROMPT_PATH).text
    assert not body.startswith("---") and "version: extraction-v1" not in body


@pytest.mark.parametrize(
    "phrase",
    [
        "Extract only what is printed",
        "Do not infer, calculate",
        "null",
        "Confidence rule",
        "best guess",
        "solid black rectangle",
        "Never output a name",
        "Keep printed signs",
        "CR",
        "printed 0",
        "YYYY-MM-DD",
        "no commas",
        "unreadable",
        "Return only the JSON object",
    ],
)
def test_the_prompt_states_each_required_rule(text: str, phrase: str) -> None:
    assert phrase in text


def test_every_top_level_schema_key_is_described(text: str) -> None:
    missing = [k for k in ExtractedBill.model_fields if f"`{k}`" not in text]
    assert missing == []


def test_every_printed_totals_key_is_described(text: str) -> None:
    missing = [k for k in PrintedTotals.model_fields if f"`{k}`" not in text]
    assert missing == []


@pytest.mark.parametrize(
    "alias",
    ["ChargeType", "TaxType", "Cell", "Evidence", "Note"],
)
def test_every_enum_value_in_the_schema_is_named_in_the_prompt(text: str, alias: str) -> None:
    values = get_args(getattr(schemas, alias))
    missing = [v for v in values if f"`{v}`" not in text]
    assert missing == [], alias


def test_late_tier_windows_and_fuel_sources_are_named(text: str) -> None:
    for word in ("until", "between", "after", "english_line", "urdu_note", "both"):
        assert f"`{word}`" in text


def test_the_prompt_names_every_provider_code(text: str) -> None:
    for provider in get_args(schemas.Provider):
        assert provider in text


def test_the_prompt_asks_for_no_arithmetic_or_repair(text: str) -> None:
    lowered = text.lower()
    for forbidden in ("add them up", "recalculate", "correct the", "estimate the"):
        assert forbidden not in lowered
    assert "do not add registers together" in lowered


def test_the_prompt_holds_no_bill_specific_values() -> None:
    body = PROMPT_PATH.read_text(encoding="utf-8")
    assert not re.search(r"\b(?:KESC|IESCO|LESCO)_\d{4}\b", body)
    for value in ("19,964", "3,430", "38209", "677", "569.62"):
        assert value not in body


def test_the_schema_the_prompt_pairs_with_is_the_generated_one() -> None:
    schema: dict[str, Any] = gemini_response_schema()
    assert list(schema["properties"]) == list(ExtractedBill.model_fields)
    assert len(PROMPT_PATH.read_text(encoding="utf-8")) < 20_000


def test_the_other_prompts_are_still_unwritten_placeholders() -> None:
    for name in ("freeform", "schema_repair"):
        body = PROMPT_PATH.with_name(f"{name}.md").read_text(encoding="utf-8")
        assert f"version: {name}-v0" in body


def test_core_rule_5_follows_decision_a7(text: str) -> None:
    rule = next(line for line in text.splitlines() if line.startswith("5. "))
    assert "clearly readable handwritten number that represents bill information" in rule
    assert "identifying handwriting" in rule and "non-bill annotations" in rule
    assert "If handwriting obscures a printed value" in rule
    assert "use null for that value and add the note `handwriting_present`" in rule
    assert "If a stamp obscures a printed value" in rule
    assert "use null for that value and add the note `stamp_overlaps_values`" in rule
    assert "A circle or tick around a printed value does not change it" in rule
    assert "read the printed value" in rule
    for never_a_source in ("PAID", "bank stamps", "photo overlays", "watermarks"):
        assert never_a_source in rule
    assert "never a source of bill values" in rule
    assert "Never read a value from them" not in text  # the superseded blanket rule


def test_the_prompt_keeps_its_sections_and_six_core_rules(text: str) -> None:
    assert re.findall(r"^## (.+)$", text, re.M) == [
        "Core rules",
        "Number and date formats",
        "Fields",
        "Layouts",
    ]
    assert [ln[:3] for ln in text.splitlines() if re.match(r"\d\. ", ln)] == [
        f"{n}. " for n in range(1, 7)
    ]
