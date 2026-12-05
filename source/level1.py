"""Level 1 projection and the exact JSON writer (SPEC §11).

``project`` copies values from a validated ``ExtractedBill``. It never computes
or corrects a bill amount; the only transformations are the approved mappings
for the IESCO/LESCO new template (A1) and the readings rule (A2).
"""

from __future__ import annotations

import json
from decimal import Decimal
from typing import Any, NamedTuple

from schemas import (
    ExtractedBill,
    Level1Bill,
    Level1Charge,
    Level1Tax,
    Provider,
)


class _Totals(NamedTuple):
    charges: list[Level1Charge]
    total_charges: Decimal | None
    taxes: list[Level1Tax]
    total_taxes: Decimal | None


def _map_disco_new_template(bill: ExtractedBill) -> _Totals:
    """# DECISION A1 (approved 2026-12-05): IESCO/LESCO new-template charges.

    ``energy`` = Total Electricity Charges; ``subsidy`` = minus Subsidies (omitted when
    absent or 0); ``total_charges`` = Net Electricity Charges. Total FPA is not a charge
    line. Only a combined tax amount is printed, so ``taxes`` is ``[]`` and
    ``total_taxes`` is the combined amount (guide-confirmed). Kept in one function so an
    organizer answer to O2 can switch it.
    """
    totals = bill.printed_totals
    charges: list[Level1Charge] = []
    if totals.total_electricity_charges is not None:
        charges.append(Level1Charge(type="energy", amount=totals.total_electricity_charges))
    if totals.subsidies:  # None and 0 both mean no subsidy line
        # Implementation decision I1 (SPEC §21.6): always negative, whichever sign came back.
        charges.append(Level1Charge(type="subsidy", amount=-abs(totals.subsidies)))
    total_taxes = bill.total_taxes if bill.total_taxes is not None else totals.taxes_combined
    return _Totals(charges, totals.net_electricity_charges, [], total_taxes)


def _readings(bill: ExtractedBill) -> tuple[Decimal | None, Decimal | None]:
    """# DECISION A2 (approved 2026-12-05): readings come from a single register only.

    With none or several registers (time-of-use, net metering) both are ``None``; every
    register stays in the internal model.
    """
    if len(bill.registers) != 1:
        return None, None
    register = bill.registers[0]
    return register.previous, register.current


def project(bill: ExtractedBill, provider: Provider | None = None) -> Level1Bill:
    """Project a validated bill to Level 1. ``provider`` is the result of the provider rule.

    When ``provider`` is omitted the extracted provider is used.
    """
    previous, current = _readings(bill)
    if bill.is_disco_new_template:
        totals = _map_disco_new_template(bill)
    else:
        totals = _Totals(
            [Level1Charge(type=c.type, amount=c.amount) for c in bill.charges],
            bill.total_charges,
            [Level1Tax(type=t.type, amount=t.amount) for t in bill.taxes],
            bill.total_taxes,
        )
    return Level1Bill(
        provider=provider or bill.provider,
        tariff=bill.tariff,
        sanctioned_load_kw=bill.sanctioned_load_kw,
        bill_month=bill.bill_month,
        reading_date=bill.reading_date,
        issue_date=bill.issue_date,
        due_date=bill.due_date,
        previous_reading=previous,
        current_reading=current,
        units_consumed=bill.units_consumed,
        charges=totals.charges,
        total_charges=totals.total_charges,
        taxes=totals.taxes,
        total_taxes=totals.total_taxes,
        current_bill=bill.current_bill,
        arrears=bill.arrears,
        payable_within_due_date=bill.payable_within_due_date,
        payable_after_due_date=bill.payable_after_due_date,
    )


def failed_bill(provider: Provider | None) -> Level1Bill:
    """Level 1 for a bill that could not be read: 18 keys, nulls and empty lists (§13.4)."""
    return Level1Bill.model_validate(
        {name: ([] if name in ("charges", "taxes") else None) for name in Level1Bill.model_fields}
        | {"provider": provider}
    )


def dumps_json(value: Any) -> str:
    """Serialize with exact decimal digits: no exponents, floats rejected on purpose (§11.1)."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("non-finite amount")
        return format(value, "f")
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, list):
        return "[" + ",".join(dumps_json(item) for item in value) + "]"
    if isinstance(value, dict):
        return "{" + ",".join(json.dumps(k) + ":" + dumps_json(v) for k, v in value.items()) + "}"
    raise TypeError(f"unsupported type {type(value).__name__}")
