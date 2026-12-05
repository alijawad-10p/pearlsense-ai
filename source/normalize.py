"""Normalization: month keys, windows and table joins (SPEC §10).

Normalization changes no printed value. It assigns ``YYYY-MM`` keys, builds the
12-month window and joins the KE payment rows by key. Every discrepancy becomes
a flag in ``NormalizedBill.flags`` and the offending row stays out of ``months``.
"""

from __future__ import annotations

import re
from collections import Counter

from schemas import (
    ExtractedBill,
    HistoryRow,
    MonthUsage,
    NormalizedBill,
    PaymentRow,
    RegisterKind,
)

_MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
_NAME_LABEL = re.compile(r"^([A-Za-z]{3})[ \-']?(\d{2}|\d{4})?$")
_SLASH_LABEL = re.compile(r"^(\d{2})/(\d{2})$")
_TIER_ORDER = {"until": 0, "between": 1, "after": 2}


def parse_month_label(label: str) -> tuple[int, int | None]:
    """Return ``(month, year)`` for ``Sep25``, ``APR-25``, ``Aug 25``, ``08/26`` or ``Sep``.

    The year is None when the label has none (KE bars). Two-digit years are 20YY.
    Raises ``ValueError`` for anything else, including unknown month names.
    """
    slash = _SLASH_LABEL.match(label)
    if slash:
        month = int(slash.group(1))
        if not 1 <= month <= 12:
            raise ValueError(f"month out of range in {label!r}")
        return month, 2000 + int(slash.group(2))
    named = _NAME_LABEL.match(label)
    if not named or named.group(1).lower() not in _MONTHS:
        raise ValueError(f"unrecognised month label {label!r}")
    month = _MONTHS.index(named.group(1).lower()) + 1
    year = named.group(2)
    if year is None:
        return month, None
    return month, int(year) if len(year) == 4 else 2000 + int(year)


def add_months(key: str, delta: int) -> str:
    """Shift a ``YYYY-MM`` key by ``delta`` months."""
    year, month = int(key[:4]), int(key[5:7])
    index = year * 12 + (month - 1) + delta
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


def _key(label: str, flags: list[str], what: str) -> tuple[int, str | None] | None:
    """Parse a label to ``(month, key-or-None)``; flag and return None when unparseable."""
    try:
        month, year = parse_month_label(label)
    except ValueError:
        flags.append(f"{what}_label_unparseable:{label}")
        return None
    return month, (f"{year:04d}-{month:02d}" if year is not None else None)


def _history_keys(bill: ExtractedBill, flags: list[str]) -> list[tuple[str, HistoryRow]]:
    """Key every history row; rows that cannot be keyed are flagged and dropped."""
    rows = bill.history
    keyed: list[tuple[str, HistoryRow]] = []
    for index, row in enumerate(rows):
        parsed = _key(row.label, flags, "history")
        if parsed is None:
            continue
        month, key = parsed
        if key is None and bill.provider == "KE":
            # KE bars have no year: the last bar is the bill month, walk back one per bar.
            key = add_months(bill.bill_month, -(len(rows) - 1 - index))
            if int(key[5:7]) != month:
                flags.append(f"history_label_mismatch:{row.label}")
                continue
        if key is None:
            flags.append(f"history_label_unkeyed:{row.label}")
            continue
        keyed.append((key, row))
    return keyed


def _usage(row: HistoryRow) -> MonthUsage:
    return MonthUsage(
        units=row.units,
        bill=row.bill,
        payment_cell=row.payment_cell,
        payment=row.payment,
        status=row.status,
        billed=None,
        paid_on=None,
    )


def _join_payment(usage: MonthUsage | None, row: PaymentRow) -> MonthUsage:
    """Add a KE payment row to a month (creating the month if the bars lack it)."""
    base = usage or MonthUsage(
        units=None, bill=None, payment_cell="blank", payment=None, status=None, billed=None,
        paid_on=None,
    )  # fmt: skip
    has_payment = row.payment is not None
    return MonthUsage(
        units=base.units,
        bill=base.bill if base.bill is not None else row.billed,
        payment_cell="amount" if has_payment else base.payment_cell,
        payment=row.payment if has_payment else base.payment,
        status=base.status,
        billed=row.billed,
        paid_on=row.paid_on,
    )


def _register_kind(bill: ExtractedBill) -> RegisterKind:
    labels = [(r.label or "").lower() for r in bill.registers]
    if not labels:
        return "none"
    if len(labels) == 1:
        return "single"
    if any("import" in label for label in labels):
        return "net_metering"
    if any("peak" in label for label in labels):
        return "time_of_use"
    if "net_metering_label" in bill.net_metering_evidence:
        return "net_metering"
    return "multiple"


def normalize(bill: ExtractedBill) -> NormalizedBill:
    """Build the ``NormalizedBill`` for a validated bill; discrepancies become flags."""
    flags: list[str] = []
    current = bill.bill_month
    lowest, highest = add_months(current, -12), current

    keyed = _history_keys(bill, flags)
    counts = Counter(key for key, _ in keyed)
    months: dict[str, MonthUsage] = {}
    reported: set[str] = set()
    for key, row in keyed:
        if counts[key] > 1:
            if key not in reported:
                reported.add(key)
                flags.append(f"history_duplicate_month:{key}")
        elif not lowest <= key <= highest:
            flags.append(f"history_month_out_of_range:{key}")
        else:
            months[key] = _usage(row)

    window = [add_months(current, -12 + i) for i in range(12)]
    if bill.history:  # an empty table is reported by check C7, not as twelve gaps
        expected = window + ([current] if bill.provider == "KE" else [])
        flags.extend(f"history_gap:{key}" for key in expected if key not in months)

    seen_payments: set[str] = set()
    for payment in bill.payment_history:
        parsed = _key(payment.label, flags, "payment")
        if parsed is None:
            continue
        pkey = parsed[1]
        if pkey is None:
            flags.append(f"payment_label_unkeyed:{payment.label}")
        elif pkey in seen_payments:
            flags.append(f"payment_duplicate_month:{pkey}")
        elif not lowest <= pkey <= highest:
            flags.append(f"payment_month_out_of_range:{pkey}")
        else:
            seen_payments.add(pkey)
            months[pkey] = _join_payment(months.get(pkey), payment)

    fuel = bill.fuel_adjustment
    if (
        fuel
        and fuel.reference_month
        and not add_months(current, -6) <= fuel.reference_month < current
    ):
        flags.append("fuel_reference_month_out_of_range")

    return NormalizedBill(
        current_month=current,
        window_12=window,
        months=dict(sorted(months.items())),
        single_register=bill.registers[0] if len(bill.registers) == 1 else None,
        register_kind=_register_kind(bill),
        history_layout="ke_13" if bill.provider == "KE" else "disco_12",
        late_tiers=sorted(bill.late_tiers, key=lambda t: _TIER_ORDER[t.window]),
        flags=flags,
    )
