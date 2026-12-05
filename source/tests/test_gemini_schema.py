"""Generated Gemini response schema tests (SPEC §7.2, §18.2). No network."""

from __future__ import annotations

import json
from typing import Any, get_args

import jsonschema
import pytest
from factories import charge, hist, make_bill, reg, tax
from pydantic import ValidationError

import schemas
from schemas import (
    GEMINI_SCHEMA_KEYWORDS,
    ExtractedBill,
    PrintedTotals,
    gemini_response_schema,
)


def walk(node: Any) -> Any:
    """Yield every schema node (dicts that describe a type) in the tree."""
    if isinstance(node, dict):
        yield node
        for value in node.get("properties", {}).values():
            yield from walk(value)
        if "items" in node:
            yield from walk(node["items"])


def keywords(node: Any) -> set[str]:
    found: set[str] = set()
    for sub in walk(node):
        found |= set(sub)
    return found


def test_only_permitted_keywords_are_used() -> None:
    used = keywords(gemini_response_schema())
    assert used <= GEMINI_SCHEMA_KEYWORDS, sorted(used - GEMINI_SCHEMA_KEYWORDS)


def test_no_refs_defs_or_patterns_anywhere() -> None:
    text = json.dumps(gemini_response_schema())
    for banned in ("$ref", "$defs", '"pattern"', '"anyOf"', '"default"', '"minLength"'):
        assert banned not in text


def test_every_object_requires_every_key_and_forbids_extras() -> None:
    objects = [n for n in walk(gemini_response_schema()) if n.get("type") == "object"]
    assert len(objects) >= 8
    for node in objects:
        assert node["required"] == list(node["properties"])
        assert node["additionalProperties"] is False


def test_top_level_keys_match_the_model_in_order() -> None:
    schema = gemini_response_schema()
    assert list(schema["properties"]) == list(ExtractedBill.model_fields)


def test_amounts_are_strings_never_numbers() -> None:
    props = gemini_response_schema()["properties"]
    assert props["units_consumed"] == {"type": ["string", "null"]}
    for node in walk(gemini_response_schema()):
        kinds = node["type"] if isinstance(node.get("type"), list) else [node.get("type")]
        assert "number" not in kinds and "integer" not in kinds


def test_nullable_dates_and_enums() -> None:
    props = gemini_response_schema()["properties"]
    assert props["reading_date"] == {"type": ["string", "null"], "format": "date"}
    assert props["provider"] == {"type": "string", "enum": ["KE", "LESCO", "IESCO"]}
    assert props["history"]["items"]["properties"]["payment_cell"]["enum"] == [
        "amount",
        "blank",
        "unreadable",
    ]


def test_the_compact_schema_has_no_descriptions_titles_or_array_limits() -> None:
    """SPEC §9.10 fallback 1: the provider rejected the verbose schema as too complex."""
    found: set[str] = set()
    for node in walk(gemini_response_schema()):
        found |= set(node)
    assert not found & {"description", "title", "maxItems", "minItems", "pattern", "default"}


def test_local_validation_still_enforces_what_the_provider_schema_omits() -> None:
    """Patterns and array limits live in Pydantic, which stays authoritative."""
    base = json.loads(make_bill().model_dump_json())
    too_many = base | {"history": [json.loads(json.dumps(hist("Sep25"))) for _ in range(14)]}
    with pytest.raises(ValidationError):
        ExtractedBill.model_validate_json(json.dumps(too_many))
    assert not jsonschema.Draft202012Validator(gemini_response_schema()).is_valid(
        base | {"bill_month": 202609}
    )
    bad_month = base | {"bill_month": "2026-13"}
    with pytest.raises(ValidationError):
        ExtractedBill.model_validate_json(json.dumps(bad_month))
    # the compact schema alone would let this through; the local model is what rejects it
    assert jsonschema.Draft202012Validator(gemini_response_schema()).is_valid(bad_month)


@pytest.mark.parametrize(
    ("path", "alias"),
    [
        (("properties", "provider"), "Provider"),
        (("properties", "charges", "items", "properties", "type"), "ChargeType"),
        (("properties", "taxes", "items", "properties", "type"), "TaxType"),
        (("properties", "history", "items", "properties", "payment_cell"), "Cell"),
        (("properties", "notes", "items"), "Note"),
        (("properties", "net_metering_evidence", "items"), "Evidence"),
    ],
)
def test_enums_match_the_local_literals(path: tuple[str, ...], alias: str) -> None:
    node: Any = gemini_response_schema()
    for part in path:
        node = node[part]
    assert node["enum"] == list(get_args(getattr(schemas, alias)))


def test_nested_lists_are_arrays_of_inlined_required_objects() -> None:
    props = gemini_response_schema()["properties"]
    for name in ("registers", "charges", "taxes", "late_tiers", "history", "payment_history"):
        item = props[name]["items"]
        assert props[name]["type"] == "array" and item["type"] == "object"
        assert item["required"] == list(item["properties"])
    assert props["printed_totals"]["type"] == "object"
    assert props["fuel_adjustment"]["type"] == ["object", "null"]
    assert list(props["printed_totals"]["properties"]) == list(PrintedTotals.model_fields)


def test_each_call_returns_a_fresh_dict() -> None:
    first = gemini_response_schema()
    first["properties"].clear()
    assert gemini_response_schema()["properties"]


def test_a_valid_bill_conforms_to_the_generated_schema() -> None:
    bill = make_bill(
        provider="KE",
        registers=[reg(label="Total", previous="100", current="177", units="77")],
        charges=[charge("energy", "1234.50")],
        taxes=[tax("gst", "210.10")],
        history=[hist("Sep25", units="77", bill="1500")],
        units_consumed="77",
        due_date="2026-09-22",
    )
    payload = json.loads(bill.model_dump_json())
    jsonschema.Draft202012Validator(gemini_response_schema()).validate(payload)


def test_a_wrong_shape_is_rejected_by_the_schema() -> None:
    bill = make_bill()
    payload = json.loads(bill.model_dump_json())
    del payload["tariff"]
    errors = list(jsonschema.Draft202012Validator(gemini_response_schema()).iter_errors(payload))
    assert errors


def test_schema_size_is_reported_for_the_proof_of_concept() -> None:
    size = len(json.dumps(gemini_response_schema(), separators=(",", ":")))
    assert 1_000 < size < 8_000  # the verbose version (11 KB) was rejected as too complex
