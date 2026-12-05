"""Schema validation tests (SPEC §7.1, §18.2): required fields, nulls, strictness."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest
from factories import blank_data, charge, hist, make_bill, reg, tax, tier
from pydantic import ValidationError

from schemas import ExtractedBill, Level1Bill, parse_amount, parse_iso_date


def test_minimal_all_null_bill_is_valid() -> None:
    bill = make_bill()
    assert bill.tariff is None
    assert bill.charges == []
    assert bill.printed_totals.total_fpa is None


@pytest.mark.parametrize("key", list(blank_data()))
def test_every_key_is_required(key: str) -> None:
    data = blank_data()
    del data[key]
    with pytest.raises(ValidationError, match="Field required"):
        ExtractedBill.model_validate(data)


def test_required_scalars_cannot_be_null() -> None:
    for key in ("provider", "bill_month"):
        data = blank_data() | {key: None}
        with pytest.raises(ValidationError):
            ExtractedBill.model_validate(data)


def test_unknown_keys_are_rejected_not_stripped() -> None:
    with pytest.raises(ValidationError, match="Extra inputs"):
        ExtractedBill.model_validate(blank_data() | {"account_number": "123"})
    totals = blank_data()["printed_totals"] | {"surprise": "1"}
    with pytest.raises(ValidationError, match="Extra inputs"):
        ExtractedBill.model_validate(blank_data() | {"printed_totals": totals})


@pytest.mark.parametrize(
    "bad", ["1,243", "Rs 5", "1e3", " 5", "5.", ".5", "--5", "", 1243, 12.5, True]
)
def test_amounts_must_be_plain_digit_strings(bad: Any) -> None:
    with pytest.raises(ValidationError):
        make_bill(total_charges=bad)


@pytest.mark.parametrize(
    ("text", "expected"),
    [("1243", "1243"), ("-38209", "-38209"), ("370.76", "370.76"), ("1678.50", "1678.50")],
)
def test_amounts_keep_printed_precision(text: str, expected: str) -> None:
    value = make_bill(total_charges=text).total_charges
    assert value == Decimal(expected)
    assert str(value) == expected  # trailing zero preserved


def test_parse_amount_rejects_non_finite_decimals() -> None:
    with pytest.raises(ValueError, match="finite"):
        parse_amount(Decimal("NaN"))


@pytest.mark.parametrize("bad", ["2026-9-5", "05/09/2026", "20260905", "2026-02-30", 20260905])
def test_dates_must_be_real_iso_strings(bad: Any) -> None:
    with pytest.raises(ValidationError):
        make_bill(due_date=bad)
    with pytest.raises(ValueError, match="date"):
        parse_iso_date(bad)


def test_a_null_date_is_allowed_on_optional_fields_only() -> None:
    assert make_bill(due_date=None).due_date is None


def test_valid_dates_parse() -> None:
    assert make_bill(due_date="2026-09-22").due_date is not None


@pytest.mark.parametrize("bad", ["2026-13", "2026-00", "26-09", "2026-9", "Sep 2026"])
def test_bill_month_must_be_year_month(bad: str) -> None:
    with pytest.raises(ValidationError):
        make_bill(bill_month=bad)


def test_unknown_provider_and_enum_values_are_rejected() -> None:
    with pytest.raises(ValidationError):
        make_bill(provider="WAPDA")
    with pytest.raises(ValidationError):
        make_bill(charges=[charge("tariff", "5")])
    with pytest.raises(ValidationError):
        make_bill(taxes=[tax("vat", "5")])


def _label_ok(label: str) -> bool:
    """True when ``label`` is accepted on a charge, a tax and a meter register alike."""
    try:
        make_bill(
            charges=[charge("energy", "5", label=label)],
            taxes=[tax("gst", "5", label=label)],
            registers=[reg(label=label)],
        )
    except ValidationError:
        return False
    return True


@pytest.mark.parametrize(
    "label",
    [
        "Sales Tax (GST)",
        "Electricity Duty",
        "A.B, C: D; E/F 5% G&H + 'I' -J",
        "Duty #1",  # the ASCII "other punctuation" characters outside the old allowlist
        "TV Fee*",
        "Extra!",
        'Quote "x"',
        "Why?",
        "a@b",
        "back\\slash",
        "under_score",
        "Tax \u2013 A",  # en dash (Pd)
        "[Tax] {A}",  # Ps and Pe
        "\u201cTax\u201d",  # curly quotes (Pi and Pf)
        "a" * 60,
        "7",
    ],
)
def test_labels_accept_letters_digits_and_any_punctuation(label: str) -> None:
    assert _label_ok(label)


@pytest.mark.parametrize(
    "label",
    [
        "",
        "a" * 61,
        "Name: <script>",
        "a<b",
        "a>b",
        "a\nb",
        "a\rb",
        "a\tb",
        "a\x00b",
        "a\x7fb",
        "a\x1bb",
        "a\u200bb",  # zero-width space (Cf)
        "a\u00a0b",  # no-break space (Zs)
        "a\u2028b",  # line separator (Zl)
        "a=b",
        "a$b",
        "a|b",  # Sm
        "a^b",  # Sk
        "a\U0001f600",  # emoji (So)
        "Caf\u00e9",  # non-ASCII letters stay out: labels are English (the prompt says so)
        "\u0679\u06cc",
    ],
)
def test_labels_reject_controls_symbols_blanks_and_overlong_text(label: str) -> None:
    assert not _label_ok(label)


def test_the_label_limit_applies_to_every_label_field() -> None:
    long = "a" * 61
    with pytest.raises(ValidationError):
        make_bill(charges=[charge("energy", "5", label=long)])
    with pytest.raises(ValidationError):
        make_bill(taxes=[tax("gst", "5", label=long)])
    with pytest.raises(ValidationError):
        make_bill(registers=[reg(label=long)])
    assert make_bill(registers=[reg(label=None)]).registers[0].label is None


def test_month_labels_keep_their_own_stricter_pattern() -> None:
    with pytest.raises(ValidationError):
        make_bill(history=[hist("Duty #1")])


def test_payment_is_set_exactly_when_cell_is_amount() -> None:
    ok = hist("Sep25", payment_cell="amount", payment="0")
    assert make_bill(history=[ok]).history[0].payment == Decimal(0)
    with pytest.raises(ValidationError, match="payment_cell"):
        make_bill(history=[hist("Sep25", payment_cell="amount", payment=None)])
    with pytest.raises(ValidationError, match="payment_cell"):
        make_bill(history=[hist("Sep25", payment_cell="blank", payment="5")])


@pytest.mark.parametrize("label", ["Sep25", "SEP25", "APR-25", "Aug 25", "08/26", "Sep"])
def test_month_labels_accepted(label: str) -> None:
    assert make_bill(history=[hist(label)]).history[0].label == label


@pytest.mark.parametrize("label", ["September 2025", "S", "2025-09"])
def test_month_labels_rejected(label: str) -> None:
    with pytest.raises(ValidationError):
        make_bill(history=[hist(label)])


@pytest.mark.parametrize(
    ("field", "item", "limit"),
    [
        ("history", hist("Sep25"), 13),
        ("charges", charge("other", "1"), 20),
        ("taxes", tax("gst", "1"), 20),
        ("registers", reg(), 8),
        ("late_tiers", tier("after"), 4),
    ],
)
def test_list_caps(field: str, item: dict[str, Any], limit: int) -> None:
    ok = ExtractedBill.model_validate(blank_data() | {field: [item] * limit})
    assert len(getattr(ok, field)) == limit
    with pytest.raises(ValidationError):
        ExtractedBill.model_validate(blank_data() | {field: [item] * (limit + 1)})


def test_models_are_frozen_and_not_coerced() -> None:
    bill = make_bill()
    with pytest.raises(ValidationError):
        bill.tariff = "A1"
    with pytest.raises(ValidationError):
        make_bill(units_consumed=5.0)


def test_layout_detection() -> None:
    assert make_bill(totals={"total_electricity_charges": "100"}).is_disco_new_template
    assert not make_bill("KE", totals={"total_electricity_charges": "100"}).is_disco_new_template
    assert make_bill("LESCO", totals={"lesco_charges_total": "1"}).is_lesco_old_layout
    assert not make_bill("IESCO", totals={"lesco_charges_total": "1"}).is_lesco_old_layout


def test_level1_bill_has_the_eighteen_keys_in_order() -> None:
    assert list(Level1Bill.model_fields) == [
        "provider", "tariff", "sanctioned_load_kw", "bill_month", "reading_date", "issue_date",
        "due_date", "previous_reading", "current_reading", "units_consumed", "charges",
        "total_charges", "taxes", "total_taxes", "current_bill", "arrears",
        "payable_within_due_date", "payable_after_due_date",
    ]  # fmt: skip
