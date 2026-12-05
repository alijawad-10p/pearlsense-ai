"""Level 1 projection and JSON writer tests (SPEC §11, §18.2)."""

from __future__ import annotations

import json
import re
from decimal import Decimal
from typing import Any

import pytest
from factories import charge, make_bill, reg, tax

from level1 import dumps_json, failed_bill, project

KEYS = [
    "provider", "tariff", "sanctioned_load_kw", "bill_month", "reading_date", "issue_date",
    "due_date", "previous_reading", "current_reading", "units_consumed", "charges",
    "total_charges", "taxes", "total_taxes", "current_bill", "arrears",
    "payable_within_due_date", "payable_after_due_date",
]  # fmt: skip


def test_projection_has_eighteen_keys_in_order_even_when_everything_is_null() -> None:
    out = project(make_bill("KE", bill_month="2026-04")).to_dict()
    assert list(out) == KEYS
    nulls = [k for k, v in out.items() if v is None]
    assert set(nulls) == set(KEYS) - {"provider", "bill_month", "charges", "taxes"}
    assert out["charges"] == [] and out["taxes"] == []


def test_values_are_copied_not_recomputed() -> None:
    bill = make_bill(
        "KE",
        tariff="A1-R",
        sanctioned_load_kw="3",
        reading_date="2026-09-01",
        due_date="2026-09-22",
        units_consumed="159",
        charges=[charge("fixed", "75"), charge("quarterly_adjustment", "-12.5")],
        total_charges="999",  # deliberately not the sum: it must be copied as printed
        taxes=[tax("gst", "1.50")],
        total_taxes="1.50",
        current_bill="7620.53",
        arrears="-0.41",
        payable_within_due_date="7621",
        payable_after_due_date="8383",
    )
    out = project(bill).to_dict()
    assert out["tariff"] == "A1-R"
    assert out["reading_date"] == "2026-09-01" and out["issue_date"] is None
    assert out["total_charges"] == Decimal(999)
    assert out["charges"] == [
        {"type": "fixed", "amount": Decimal(75)},
        {"type": "quarterly_adjustment", "amount": Decimal("-12.5")},
    ]
    assert str(out["taxes"][0]["amount"]) == "1.50"
    assert out["arrears"] == Decimal("-0.41")


def test_provider_argument_overrides_the_extracted_provider() -> None:
    assert project(make_bill("KE"), "LESCO").provider == "LESCO"
    assert project(make_bill("KE")).provider == "KE"


def test_charge_labels_and_extra_fields_do_not_reach_level1() -> None:
    bill = make_bill("KE", charges=[charge("energy", "5", label="Variable 1-100", units="10")])
    assert set(project(bill).to_dict()["charges"][0]) == {"type", "amount"}


def test_a2_single_register_gives_readings() -> None:  # DECISION A2
    bill = make_bill(registers=[reg(previous="1393", current="2636")])
    out = project(bill)
    assert (out.previous_reading, out.current_reading) == (Decimal(1393), Decimal(2636))


@pytest.mark.parametrize(
    "registers",
    [[], [reg(previous="1", current="2"), reg(previous="3", current="4")]],
)
def test_a2_no_or_several_registers_give_null_readings(registers: list[dict[str, Any]]) -> None:
    out = project(make_bill(registers=registers))
    assert out.previous_reading is None and out.current_reading is None


NEW_TEMPLATE = {
    "total_electricity_charges": "1500.50",
    "subsidies": "200",
    "net_electricity_charges": "1300.50",
    "taxes_combined": "234",
    "total_fpa": "172",
}


def test_a1_new_template_mapping() -> None:  # DECISION A1
    bill = make_bill(totals=NEW_TEMPLATE, total_charges="1", charges=[charge("other", "9")])
    out = project(bill).to_dict()
    assert out["charges"] == [
        {"type": "energy", "amount": Decimal("1500.50")},
        {"type": "subsidy", "amount": Decimal(-200)},
    ]
    assert out["total_charges"] == Decimal("1300.50")
    assert out["taxes"] == [] and out["total_taxes"] == Decimal(234)


def test_a1_subsidy_is_negative_whichever_sign_was_returned() -> None:
    for printed in ("200", "-200"):
        bill = make_bill(totals=NEW_TEMPLATE | {"subsidies": printed})
        assert project(bill).charges[1].amount == Decimal(-200)


@pytest.mark.parametrize("subsidy", [None, "0"])
def test_a1_omits_the_subsidy_line_when_none_or_zero(subsidy: str | None) -> None:
    out = project(make_bill(totals=NEW_TEMPLATE | {"subsidies": subsidy}))
    assert [c.type for c in out.charges] == ["energy"]


def test_a1_prefers_a_printed_total_taxes_over_the_combined_fallback() -> None:
    out = project(make_bill(total_taxes="240", totals=NEW_TEMPLATE))
    assert out.total_taxes == Decimal(240)


def test_a1_does_not_apply_to_ke_or_old_layout() -> None:
    ke = project(make_bill("KE", charges=[charge("fixed", "75")], totals=NEW_TEMPLATE))
    assert [c.type for c in ke.charges] == ["fixed"]
    old = make_bill(
        "LESCO", charges=[charge("energy", "938.5")], totals={"lesco_charges_total": "1"}
    )
    assert [c.amount for c in project(old).charges] == [Decimal("938.5")]


def test_failed_bill_has_all_keys_nulls_and_empty_lists() -> None:
    out = failed_bill("IESCO").to_dict()
    assert list(out) == KEYS
    assert out["provider"] == "IESCO" and out["charges"] == [] and out["taxes"] == []
    assert all(v is None for k, v in out.items() if k not in ("provider", "charges", "taxes"))
    assert failed_bill(None).provider is None


@pytest.mark.parametrize(
    ("value", "text"),
    [
        (Decimal(1243), "1243"),
        (Decimal("370.76"), "370.76"),
        (Decimal("-0.41"), "-0.41"),
        (Decimal("1678.50"), "1678.50"),
        (Decimal(-38209), "-38209"),
        (Decimal(0), "0"),
        (Decimal("1E+3"), "1000"),
        (None, "null"),
        (True, "true"),
        (7, "7"),
        ("Rs é", '"Rs é"'),
        ([], "[]"),
    ],
)
def test_dumps_json_cases(value: Any, text: str) -> None:
    assert dumps_json(value) == text


@pytest.mark.parametrize("bad", [Decimal("NaN"), Decimal("Infinity")])
def test_dumps_json_rejects_non_finite(bad: Decimal) -> None:
    with pytest.raises(ValueError, match="non-finite"):
        dumps_json(bad)


def test_dumps_json_rejects_floats() -> None:
    with pytest.raises(TypeError, match="float"):
        dumps_json(1.5)


def test_level1_output_round_trips_exactly() -> None:
    bill = make_bill(
        "KE",
        charges=[charge("energy", "1678.50"), charge("subsidy", "-38209")],
        total_charges="0",
        current_bill="370.76",
        due_date="2026-09-22",
    )
    source = project(bill).to_dict()
    text = dumps_json(source)
    back = json.loads(text, parse_float=Decimal, parse_int=Decimal)
    assert list(back) == list(source)
    assert back["charges"][0]["amount"] == Decimal("1678.50")
    assert "1678.50" in text and not re.search(r"\d[eE][+-]?\d", text)
    assert back["due_date"] == "2026-09-22" and back["tariff"] is None
