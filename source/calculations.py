"""Pure numeric helpers for the Level 2 answers (SPEC §12). No model, no I/O.

Everything works on the validated ``ExtractedBill`` and its ``NormalizedBill``. Amounts stay
``Decimal``. A missing value is ``None`` and is never replaced, estimated or defaulted.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from normalize import add_months
from schemas import ExtractedBill, MonthUsage, NormalizedBill

#: A printed payment matches a printed bill within PKR 1, because payments are rounded (§12.1).
PAYMENT_TOLERANCE = Decimal(1)

PaymentState = Literal[
    "nothing_due", "no_payment", "paid", "partial", "not_shown", "unknown", "no_usable_row"
]

MONTH_NAMES = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)  # fmt: skip
SUMMER = frozenset({6, 7, 8})
WINTER = frozenset({12, 1, 2})


def month_text(key: str) -> str:
    """``2026-09`` as ``September 2026``."""
    return f"{MONTH_NAMES[int(key[5:7]) - 1]} {key[:4]}"


def month_number(key: str) -> int:
    return int(key[5:7])


def units_in(norm: NormalizedBill, key: str) -> Decimal | None:
    """Printed units of month ``key``, or ``None`` when that month is not usable."""
    usage = norm.months.get(key)
    return usage.units if usage is not None else None


def current_units(bill: ExtractedBill, norm: NormalizedBill) -> Decimal | None:
    """Current-month units: the printed total, else the current month's printed bar."""
    return (
        bill.units_consumed
        if bill.units_consumed is not None
        else units_in(norm, norm.current_month)
    )


def window_units(norm: NormalizedBill) -> list[tuple[str, Decimal | None]]:
    """``(month key, units)`` for the 12 months before the bill month, oldest first."""
    return [(key, units_in(norm, key)) for key in norm.window_12]


def mean(values: Iterable[Decimal]) -> Decimal | None:
    items = list(values)
    return sum(items, Decimal(0)) / len(items) if items else None


def percent_of(part: Decimal, base: Decimal) -> Decimal | None:
    """``part / base * 100``, or ``None`` unless the baseline is greater than 0 (§12.1)."""
    return part * 100 / base if base > 0 else None


def round_to(value: Decimal, places: int) -> Decimal:
    return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def highest(pairs: Sequence[tuple[str, Decimal | None]]) -> tuple[Decimal, list[str]] | None:
    """The maximum units and every month that has it (a tie lists all), ignoring unusable months."""
    usable = [(key, value) for key, value in pairs if value is not None]
    if not usable:
        return None
    top = max(value for _, value in usable)
    return top, [key for key, value in usable if value == top]


def season_keys(norm: NormalizedBill, months: frozenset[int]) -> list[str]:
    """Window months whose calendar month is in ``months``, in window order."""
    return [key for key in norm.window_12 if month_number(key) in months]


def total_and_count(norm: NormalizedBill, keys: Sequence[str]) -> tuple[Decimal, int]:
    """Sum and count of the usable units among ``keys``."""
    values = [v for k in keys if (v := units_in(norm, k)) is not None]
    return sum(values, Decimal(0)), len(values)


def classify_payment(usage: MonthUsage | None) -> PaymentState:
    """SPEC §12.2 Q8, first match wins. A blank cell is not shown; unreadable is unknown.

    A month with no usable history row at all is its own state: nothing is claimed about what
    the bill prints for it.
    """
    if usage is None:
        return "no_usable_row"
    if usage.bill is not None and usage.bill <= 0:
        return "nothing_due"
    if usage.payment_cell == "unreadable":
        return "unknown"
    if usage.payment_cell == "blank" or usage.payment is None:
        return "not_shown"
    if usage.bill is None:
        return "unknown"
    if usage.payment == 0:
        return "no_payment"
    if usage.payment >= usage.bill - PAYMENT_TOLERANCE:
        return "paid"
    return "partial"


def payment_keys(bill: ExtractedBill, norm: NormalizedBill) -> list[str]:
    """Months Q8 judges: the 12 window months, or for KE the months its payment table prints."""
    if bill.provider != "KE":
        return list(norm.window_12)
    return [
        key
        for key, usage in norm.months.items()
        if usage.billed is not None or usage.paid_on is not None or usage.payment_cell == "amount"
    ]


def bill_amounts(norm: NormalizedBill, keys: Sequence[str]) -> list[tuple[str, Decimal]]:
    """Printed bill amounts (zero and negative included as printed) for ``keys``."""
    out: list[tuple[str, Decimal]] = []
    for key in keys:
        usage = norm.months.get(key)
        if usage is not None and usage.bill is not None:
            out.append((key, usage.bill))
    return out


def previous_months(norm: NormalizedBill, count: int) -> list[str]:
    """The ``count`` months before the bill month, oldest first (B-count ... B-1)."""
    return [add_months(norm.current_month, -i) for i in range(count, 0, -1)]
