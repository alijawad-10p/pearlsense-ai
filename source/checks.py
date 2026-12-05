"""Arithmetic checks on printed values (SPEC §13.3).

Each check returns ``pass``, ``flag`` or ``n/a`` with the numbers it compared.
Checks never change a value: a flag may be a mistake in the extraction or the bill's
own inconsistency, and a pass does not prove the extraction is correct.
Tolerances: PKR 1 for amounts, 1 unit for units, 0.01 for percentages.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from schemas import ExtractedBill, NormalizedBill, Provider

Status = Literal["pass", "flag", "n/a"]

_PROVIDER_PREFIXES: dict[str, Provider] = {"KESC_": "KE", "LESCO_": "LESCO", "IESCO_": "IESCO"}

AMOUNT_TOL = Decimal(1)
UNIT_TOL = Decimal(1)
PCT_TOL = Decimal("0.01")
_HISTORY_FLAGS = ("history_", "payment_")


@dataclass(frozen=True)
class CheckResult:
    """Outcome of one check, with a one-line statement of what was compared."""

    id: str
    status: Status
    detail: str


def _na(check_id: str, why: str) -> CheckResult:
    return CheckResult(check_id, "n/a", why)


def _compare(check_id: str, left: Decimal, right: Decimal, tol: Decimal, what: str) -> CheckResult:
    ok = abs(left - right) <= tol
    sign = "=" if ok else "!="
    return CheckResult(check_id, "pass" if ok else "flag", f"{what}: {left} {sign} {right}")


def _all(check_id: str, parts: Sequence[CheckResult]) -> CheckResult:
    """Combine sub-comparisons: n/a when none ran, flag if any flagged, else pass."""
    ran = [p for p in parts if p.status != "n/a"]
    if not ran:
        return _na(check_id, "values not printed")
    status: Status = "flag" if any(p.status == "flag" for p in ran) else "pass"
    return CheckResult(check_id, status, "; ".join(p.detail for p in ran))


def _sum(values: Sequence[Decimal]) -> Decimal:
    return sum(values, Decimal(0))


def c1_late_tier_surcharges(bill: ExtractedBill) -> CheckResult:
    """C1: each tier's payable minus payable-within equals that tier's surcharge."""
    base = bill.payable_within_due_date
    if base is None or base <= 0 or bill.payable_after_due_date is None:
        return _na("C1", "nothing is payable by the due date, or no after-due amount is printed")
    parts = [
        _compare(
            "C1", t.payable - base, t.surcharge, AMOUNT_TOL, f"tier {t.window} payable - within"
        )
        for t in bill.late_tiers
        if base is not None and t.payable is not None and t.surcharge is not None
    ]
    return _all("C1", parts)


def c2_after_is_highest(bill: ExtractedBill) -> CheckResult:
    """C2: payable_after_due_date equals the highest tier payable."""
    payables = [t.payable for t in bill.late_tiers if t.payable is not None]
    if bill.payable_after_due_date is None or not payables:
        return _na("C2", "no after-due amount or tier payables")
    return _compare(
        "C2",
        bill.payable_after_due_date,
        max(payables),
        AMOUNT_TOL,
        "payable after vs highest tier",
    )


def c3_single_register(bill: ExtractedBill) -> CheckResult:
    """C3: (current - previous) x multiplier = units consumed, for a single register."""
    if len(bill.registers) != 1 or bill.units_consumed is None:
        return _na("C3", "not a single register, or no units printed")
    reg = bill.registers[0]
    if reg.previous is None or reg.current is None:
        return _na("C3", "readings not printed")
    factor = reg.multiplier if reg.multiplier is not None else Decimal(1)
    return _compare(
        "C3", (reg.current - reg.previous) * factor, bill.units_consumed, UNIT_TOL, "register units"
    )


def c4_charges_sum(bill: ExtractedBill) -> CheckResult:
    """C4: the charge amounts add up to total_charges."""
    if bill.total_charges is None or not bill.charges:
        return _na("C4", "no charge lines or no total")
    return _compare(
        "C4",
        _sum([c.amount for c in bill.charges]),
        bill.total_charges,
        AMOUNT_TOL,
        "sum of charges",
    )


def c5_taxes_sum(bill: ExtractedBill) -> CheckResult:
    """C5: the tax amounts add up to total_taxes (only when lines are listed)."""
    if bill.total_taxes is None or not bill.taxes:
        return _na("C5", "no tax lines or no total")
    return _compare(
        "C5", _sum([t.amount for t in bill.taxes]), bill.total_taxes, AMOUNT_TOL, "sum of taxes"
    )


def c6_date_order(bill: ExtractedBill) -> CheckResult:
    """C6: reading_date <= issue_date <= due_date."""
    dates = [d for d in (bill.reading_date, bill.issue_date, bill.due_date) if d is not None]
    if len(dates) < 2:
        return _na("C6", "fewer than two dates printed")
    ordered = dates == sorted(dates)
    order = " <= ".join(d.isoformat() for d in dates)
    return CheckResult("C6", "pass" if ordered else "flag", f"date order: {order}")


def c7_history_window(bill: ExtractedBill, norm: NormalizedBill) -> CheckResult:
    """C7: the 12 window months are all present and no history label was flagged."""
    if not bill.history:
        return CheckResult("C7", "flag", "no consumption history extracted")
    missing = [k for k in norm.window_12 if k not in norm.months]
    problems = [f for f in norm.flags if f.startswith(_HISTORY_FLAGS)]
    if missing or problems:
        return CheckResult("C7", "flag", f"missing {missing or 'none'}; flags {problems or 'none'}")
    return CheckResult("C7", "pass", "12 distinct history months match the window")


def c8_fuel_reference_units(bill: ExtractedBill, norm: NormalizedBill) -> CheckResult:
    """C8: fuel-adjustment reference units equal that month's history units."""
    fuel = bill.fuel_adjustment
    if fuel is None or fuel.reference_month is None or fuel.reference_units is None:
        return _na("C8", "no fuel-adjustment reference printed")
    month = norm.months.get(fuel.reference_month)
    if month is None or month.units is None:
        return _na("C8", f"no history units for {fuel.reference_month}")
    return _compare(
        "C8", fuel.reference_units, month.units, UNIT_TOL, f"FPA units vs {fuel.reference_month}"
    )


def _n1(bill: ExtractedBill) -> CheckResult:
    t = bill.printed_totals
    if t.total_electricity_charges is None or t.net_electricity_charges is None:
        return _na("N1", "totals not printed")
    # Implementation decision I1 (SPEC §21.6): compare against the magnitude of Subsidies.
    subsidy = abs(t.subsidies) if t.subsidies is not None else Decimal(0)
    return _compare(
        "N1",
        t.total_electricity_charges - subsidy,
        t.net_electricity_charges,
        AMOUNT_TOL,
        "total - subsidies vs net",
    )


def _n2(bill: ExtractedBill) -> CheckResult:
    t = bill.printed_totals
    parts = []
    net, taxes = t.net_electricity_charges, t.taxes_combined
    if net is not None and taxes is not None and bill.current_bill is not None:
        parts.append(
            _compare(
                "N2", net + taxes, bill.current_bill, AMOUNT_TOL, "net + taxes vs current bill"
            )
        )
    if t.net_pct is not None and t.taxes_pct is not None:
        parts.append(
            _compare("N2", t.net_pct + t.taxes_pct, Decimal(100), PCT_TOL, "net % + taxes %")
        )
    return _all("N2", parts)


def _n3(bill: ExtractedBill) -> CheckResult:
    # Implementation decision I2 (SPEC §21.6): terms as printed, blank = 0; signs unverified.
    t = bill.printed_totals
    if bill.current_bill is None or t.grand_total is None:
        return _na("N3", "current bill or grand total not printed")
    terms = [
        bill.arrears,
        t.installment,
        t.adjustments,
        t.we_credit,
        t.lock_open_credit,
        t.total_fpa,
    ]
    total = bill.current_bill + _sum([x for x in terms if x is not None])  # blank counts as 0
    parts = [_compare("N3", total, t.grand_total, AMOUNT_TOL, "bill + dues vs grand total")]
    if bill.payable_within_due_date is not None:
        parts.append(
            _compare(
                "N3",
                t.grand_total,
                bill.payable_within_due_date,
                AMOUNT_TOL,
                "grand total vs payable within",
            )
        )
    return _all("N3", parts)


def _l1(bill: ExtractedBill) -> CheckResult:
    # Implementation decision I3 (SPEC §21.6): two independent comparisons, each reported.
    t = bill.printed_totals
    within = bill.payable_within_due_date
    parts = []
    if (
        within is not None
        and t.lesco_charges_total is not None
        and t.govt_charges_total is not None
    ):
        parts.append(
            _compare(
                "L1",
                t.lesco_charges_total + t.govt_charges_total,
                within,
                AMOUNT_TOL,
                "LESCO + govt totals vs payable within",
            )
        )
    if within is not None and bill.current_bill is not None and t.total_fpa is not None:
        parts.append(
            _compare(
                "L1", bill.current_bill + t.total_fpa, within, AMOUNT_TOL, "bill + FPA vs within"
            )
        )
    return _all("L1", parts)


def _l2(bill: ExtractedBill) -> CheckResult:
    fuel, total = bill.fuel_adjustment, bill.printed_totals.total_fpa
    fpa_lines = [c.amount for c in bill.charges if c.type == "fpa"]
    on_fpa = [t.amount for t in bill.taxes if "FPA" in t.label.upper()]
    parts = []
    if fpa_lines and fuel and fuel.rate is not None and fuel.reference_units is not None:
        parts.append(
            _compare(
                "L2",
                fuel.rate * fuel.reference_units,
                fpa_lines[0],
                AMOUNT_TOL,
                "rate x units vs FPA",
            )
        )
    if fpa_lines and total is not None and on_fpa:
        parts.append(
            _compare(
                "L2", fpa_lines[0] + _sum(on_fpa), total, AMOUNT_TOL, "FPA + taxes on FPA vs total"
            )
        )
    return _all("L2", parts)


def _k1(bill: ExtractedBill) -> CheckResult:
    parts = [
        _compare("K1", c.units * c.rate, c.amount, AMOUNT_TOL, f"{c.label}: units x rate")
        for c in bill.charges
        if c.units is not None and c.rate is not None
    ]
    return _all("K1", parts)


def _k2(bill: ExtractedBill) -> CheckResult:
    t = bill.printed_totals
    parts = []
    if (
        bill.total_charges is not None
        and bill.total_taxes is not None
        and bill.current_bill is not None
    ):
        parts.append(
            _compare(
                "K2",
                bill.total_charges + bill.total_taxes,
                bill.current_bill,
                AMOUNT_TOL,
                "charges + taxes vs current bill",
            )
        )
    if (
        t.opening_balance is not None
        and t.payments_adjustment is not None
        and t.previous_dues is not None
    ):
        parts.append(
            _compare(
                "K2",
                t.opening_balance + t.payments_adjustment,
                t.previous_dues,
                AMOUNT_TOL,
                "opening + payments vs previous dues",
            )
        )
    return _all("K2", parts)


def _k3(bill: ExtractedBill) -> CheckResult:
    dues = bill.printed_totals.previous_dues
    dues = dues if dues is not None else bill.arrears
    within = bill.payable_within_due_date
    if bill.current_bill is None or dues is None or within is None:
        return _na("K3", "current bill, previous dues or payable within not printed")
    balance = bill.current_bill + dues
    if balance <= 0:
        # A credit that covers the bill leaves nothing to pay. A bill may print that as a payable
        # of zero or as the credit itself (the literal sum); either is consistent.
        floored = _compare(
            "K3", Decimal(0), within, AMOUNT_TOL, "credit covers the bill, nothing due"
        )
        literal = _compare("K3", balance, within, AMOUNT_TOL, "bill + dues vs payable within")
        if floored.status == "pass" or literal.status == "pass":
            return floored if floored.status == "pass" else literal
        return CheckResult(
            "K3",
            "flag",
            f"credit balance {balance}: payable within {within} is neither 0 nor the balance",
        )
    return _compare("K3", balance, within, AMOUNT_TOL, "bill + dues vs payable within")


def _k4(bill: ExtractedBill) -> CheckResult:
    if bill.total_charges is None:
        return _na("K4", "electricity charges not printed")
    parts = [
        _compare(
            "K4",
            bill.total_charges * t.percent / 100,
            t.surcharge,
            AMOUNT_TOL,
            f"{t.percent}% of charges vs surcharge",
        )
        for t in bill.late_tiers
        if t.percent is not None and t.surcharge is not None
    ]
    return _all("K4", parts)


def _k5(bill: ExtractedBill, norm: NormalizedBill) -> CheckResult:
    if not bill.history:
        return _na("K5", "no bars extracted")
    parts = [
        CheckResult(
            "K5", "pass" if len(bill.history) == 13 else "flag", f"{len(bill.history)} bars of 13"
        )
    ]
    last = norm.months.get(norm.current_month)
    if last is not None and last.units is not None and bill.units_consumed is not None:
        parts.append(_compare("K5", last.units, bill.units_consumed, UNIT_TOL, "last bar vs units"))
    fuel = bill.fuel_adjustment
    if fuel and fuel.reference_month and fuel.reference_units is not None:
        month = norm.months.get(fuel.reference_month)
        if month is not None and month.units is not None:
            parts.append(
                _compare("K5", fuel.reference_units, month.units, UNIT_TOL, "FCA units vs bar")
            )
    return _all("K5", parts)


def _scoped(
    ids: Sequence[str],
    applies: bool,
    fn: Callable[[ExtractedBill], CheckResult],
    bill: ExtractedBill,
) -> list[CheckResult]:
    if not applies:
        return [_na(i, "not applicable to this layout") for i in ids]
    return [fn(bill)]


def expected_provider(bill_id: str) -> Provider | None:
    """The provider the organizer's file name implies (SPEC §13.2), or ``None`` for other names."""
    for prefix, provider in _PROVIDER_PREFIXES.items():
        if bill_id.startswith(prefix):
            return provider
    return None


def run_checks(bill: ExtractedBill, norm: NormalizedBill) -> list[CheckResult]:
    """Run every check in SPEC order; layout-specific checks are n/a elsewhere."""
    results = [
        c1_late_tier_surcharges(bill),
        c2_after_is_highest(bill),
        c3_single_register(bill),
        c4_charges_sum(bill),
        c5_taxes_sum(bill),
        c6_date_order(bill),
        c7_history_window(bill, norm),
        c8_fuel_reference_units(bill, norm),
    ]
    new = bill.is_disco_new_template
    results += _scoped(["N1"], new, _n1, bill) + _scoped(["N2"], new, _n2, bill)
    results += _scoped(["N3"], new, _n3, bill)
    old = bill.is_lesco_old_layout
    results += _scoped(["L1"], old, _l1, bill) + _scoped(["L2"], old, _l2, bill)
    ke = bill.provider == "KE"
    for fn in (_k1, _k2, _k3, _k4):
        results += _scoped([fn.__name__[1:].upper()], ke, fn, bill)
    results += [_k5(bill, norm) if ke else _na("K5", "not applicable to this layout")]
    return results
