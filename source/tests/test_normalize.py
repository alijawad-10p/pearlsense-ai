"""Normalization tests (SPEC §10, §18.2): labels, KE year walk, window, joins, flags."""

from __future__ import annotations

from decimal import Decimal

import pytest
from factories import fuel, hist, make_bill, reg, tier

from normalize import add_months, normalize, parse_month_label
from schemas import PaymentRow


@pytest.mark.parametrize(
    ("label", "expected"),
    [
        ("Sep25", (9, 2025)),
        ("SEP25", (9, 2025)),
        ("APR-25", (4, 2025)),
        ("Aug 25", (8, 2025)),
        ("08/26", (8, 2026)),
        ("Sep", (9, None)),
        ("Sep 2025", (9, 2025)),
    ],
)
def test_month_label_formats(label: str, expected: tuple[int, int | None]) -> None:
    assert parse_month_label(label) == expected


@pytest.mark.parametrize("label", ["Xyz25", "13/26", "00/26", "September", ""])
def test_bad_month_labels_raise(label: str) -> None:
    with pytest.raises(ValueError, match="month"):
        parse_month_label(label)


@pytest.mark.parametrize(
    ("key", "delta", "expected"),
    [("2026-09", -12, "2025-09"), ("2026-01", -1, "2025-12"), ("2026-12", 1, "2027-01")],
)
def test_add_months(key: str, delta: int, expected: str) -> None:
    assert add_months(key, delta) == expected


def disco_rows(bill_month: str = "2026-09") -> list[dict[str, object]]:
    """Twelve rows `Mon25..` for the 12 months before the bill month, units 1..12."""
    names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    rows = []
    for i in range(12):
        key = add_months(bill_month, -12 + i)
        rows.append(hist(f"{names[int(key[5:]) - 1]}{key[2:4]}", units=str(i + 1)))
    return rows


def test_disco_window_and_two_column_ordering_are_independent_of_printed_order() -> None:
    rows = disco_rows()
    shuffled = rows[1::2] + rows[0::2]  # two-column print order
    norm = normalize(make_bill(history=shuffled))
    assert norm.window_12[0] == "2025-09" and norm.window_12[-1] == "2026-08"
    assert list(norm.months) == norm.window_12  # sorted by key
    assert norm.months["2025-09"].units == Decimal(1)
    assert norm.history_layout == "disco_12" and norm.flags == []


def test_current_month_is_not_in_the_disco_window() -> None:
    norm = normalize(make_bill(history=disco_rows()))
    assert norm.current_month == "2026-09" and "2026-09" not in norm.window_12


KE_NAMES = [
    "Sep",
    "Oct",
    "Nov",
    "Dec",
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
]


def test_ke_bars_walk_back_from_the_bill_month() -> None:
    bars = [hist(name, units=str(i)) for i, name in enumerate(KE_NAMES)]
    norm = normalize(make_bill("KE", history=bars))
    assert norm.history_layout == "ke_13" and norm.flags == []
    assert norm.months["2025-09"].units == Decimal(0)
    assert norm.months["2026-09"].units == Decimal(12)  # last bar = bill month
    assert len(norm.months) == 13 and "2026-09" not in norm.window_12


def test_ke_label_that_breaks_the_walk_is_flagged_and_excluded() -> None:
    names = [*KE_NAMES[:5], "Jun", *KE_NAMES[6:]]  # sixth bar should be Feb
    norm = normalize(make_bill("KE", history=[hist(n) for n in names]))
    assert "history_label_mismatch:Jun" in norm.flags
    assert "2026-02" not in norm.months and "history_gap:2026-02" in norm.flags


def test_disco_label_without_a_year_cannot_be_keyed() -> None:
    norm = normalize(make_bill(history=[hist("Sep")]))
    assert "history_label_unkeyed:Sep" in norm.flags and norm.months == {}


def test_duplicate_months_are_flagged_once_and_excluded() -> None:
    rows = [*disco_rows(), hist("Sep25", units="99")]
    norm = normalize(make_bill(history=rows))
    assert norm.flags.count("history_duplicate_month:2025-09") == 1
    assert "2025-09" not in norm.months and "history_gap:2025-09" in norm.flags


def test_months_outside_the_window_are_flagged_and_kept_out() -> None:
    norm = normalize(make_bill(history=[*disco_rows()[1:], hist("Aug24"), hist("Oct26")]))
    assert "history_month_out_of_range:2024-08" in norm.flags
    assert "history_month_out_of_range:2026-10" in norm.flags
    assert "2024-08" not in norm.months and "2026-10" not in norm.months


def test_a_missing_month_is_a_gap_and_an_empty_table_is_not() -> None:
    norm = normalize(make_bill(history=disco_rows()[1:]))
    assert norm.flags == ["history_gap:2025-09"]
    assert normalize(make_bill()).flags == []


def test_normalization_never_changes_printed_values() -> None:
    row = hist(
        "Sep25", units="-5", bill="-377", payment_cell="amount", payment="30000", status="EX"
    )
    month = normalize(make_bill(history=[row])).months["2025-09"]
    assert (month.units, month.bill, month.payment, month.status) == (
        Decimal(-5), Decimal(-377), Decimal(30000), "EX"
    )  # fmt: skip
    assert month.payment_cell == "amount"


def test_ke_payment_rows_join_months_by_key() -> None:
    bars = [hist(name, units=str(i)) for i, name in enumerate(KE_NAMES)]
    pays = [
        {"label": "08/26", "billed": "5000", "paid_on": "2026-08-20", "payment": "5000"},
        {"label": "07/26", "billed": "4000", "paid_on": None, "payment": None},
        {"label": "06/26", "billed": "3000", "paid_on": "2026-07-01", "payment": "2500"},
    ]
    norm = normalize(make_bill("KE", history=bars, payment_history=pays))
    aug = norm.months["2026-08"]
    assert aug.units == Decimal(11) and aug.billed == Decimal(5000)
    assert aug.payment == Decimal(5000) and aug.payment_cell == "amount"
    assert aug.bill == Decimal(5000) and aug.paid_on is not None
    jul = norm.months["2026-07"]
    assert jul.payment is None and jul.payment_cell == "blank" and jul.billed == Decimal(4000)
    assert norm.months["2026-06"].payment == Decimal(2500)


def test_payment_rows_create_months_missing_from_the_bars_and_flag_problems() -> None:
    pays = [
        {"label": "08/26", "billed": "5000", "paid_on": None, "payment": "5000"},
        {"label": "08/26", "billed": "1", "paid_on": None, "payment": None},
        {"label": "01/20", "billed": "1", "paid_on": None, "payment": None},
        {"label": "Aug", "billed": "1", "paid_on": None, "payment": None},
    ]
    norm = normalize(make_bill("KE", payment_history=pays))
    assert norm.months["2026-08"].units is None and norm.months["2026-08"].billed == Decimal(5000)
    assert "payment_duplicate_month:2026-08" in norm.flags
    assert "payment_month_out_of_range:2020-01" in norm.flags
    assert "payment_label_unkeyed:Aug" in norm.flags


def test_payment_row_model_is_what_normalize_reads() -> None:
    row = PaymentRow.model_validate(
        {"label": "08/26", "billed": "1", "paid_on": None, "payment": None}
    )
    assert row.billed == Decimal(1)


@pytest.mark.parametrize(
    ("registers", "kind"),
    [
        ([], "none"),
        ([reg(label=None)], "single"),
        ([reg(label="Energy - Off Peak"), reg(label="Energy - Peak")], "time_of_use"),
        ([reg(label="Import Energy Peak"), reg(label="Export Energy Peak")], "net_metering"),
        ([reg(), reg()], "multiple"),
    ],
)
def test_register_classification(registers: list[dict[str, object]], kind: str) -> None:
    assert normalize(make_bill(registers=registers)).register_kind == kind


def test_unlabelled_registers_with_a_net_metering_label_are_net_metering() -> None:
    bill = make_bill(registers=[reg(), reg()], net_metering_evidence=["net_metering_label"])
    assert normalize(bill).register_kind == "net_metering"


def test_single_register_is_exposed_only_when_exactly_one() -> None:
    one = normalize(make_bill(registers=[reg(previous="1", current="2")]))
    assert one.single_register is not None and one.single_register.current == Decimal(2)
    assert normalize(make_bill(registers=[reg(), reg()])).single_register is None


def test_late_tiers_are_ordered_until_between_after() -> None:
    tiers = [tier("after"), tier("until"), tier("between")]
    assert [t.window for t in normalize(make_bill(late_tiers=tiers)).late_tiers] == [
        "until", "between", "after"
    ]  # fmt: skip


@pytest.mark.parametrize(
    ("ref", "flagged"),
    [
        ("2026-07", False),
        ("2026-03", False),
        ("2026-08", False),
        ("2026-02", True),
        ("2026-09", True),
    ],
)
def test_fuel_reference_month_window(ref: str, flagged: bool) -> None:
    bill = make_bill(fuel_adjustment=fuel(reference_month=ref))
    assert ("fuel_reference_month_out_of_range" in normalize(bill).flags) is flagged
