"""Generated Gemini response schema tests (SPEC §7.2, §18.2). No network."""

from __future__ import annotations

import json
from typing import Any

import jsonschema
from factories import charge, hist, make_bill, reg, tax

from schemas import GEMINI_SCHEMA_KEYWORDS, ExtractedBill, gemini_response_schema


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
    assert props["units_consumed"]["type"] == ["string", "null"]
    assert "digits" in props["units_consumed"]["description"].lower()
    for node in walk(gemini_response_schema()):
        assert "number" not in (
            node["type"] if isinstance(node.get("type"), list) else [node.get("type")]
        )


def test_nullable_dates_and_enums() -> None:
    props = gemini_response_schema()["properties"]
    assert props["reading_date"] == {"type": ["string", "null"], "format": "date"}
    assert props["provider"] == {"type": "string", "enum": ["KE", "LESCO", "IESCO"]}
    assert props["history"]["items"]["properties"]["payment_cell"]["enum"] == [
        "amount",
        "blank",
        "unreadable",
    ]


def test_array_limits_and_dropped_patterns_are_restated() -> None:
    props = gemini_response_schema()["properties"]
    assert props["charges"]["maxItems"] == 20 and props["history"]["maxItems"] == 13
    assert "YYYY-MM" in props["bill_month"]["description"]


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
    assert 1_000 < size < 40_000
