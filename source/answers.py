"""Level 2 answers Q1 to Q12 from a validated bill (SPEC §12). Deterministic: no model call.

Each ``qN`` builds plain English from the validated ``ExtractedBill`` and its ``NormalizedBill``
using the numeric helpers in ``calculations.py``. The text names the months and values used,
says so when the bill doesn't show something, and never guesses. Question wording is not here:
it always comes from the template CSV.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from itertools import pairwise
from pathlib import Path
from typing import TYPE_CHECKING, Any

import calculations as calc
from checks import CheckResult
from config import SOURCE_DIR, ModelError, PearlSenseError
from normalize import add_months
from schemas import ExtractedBill, LateTier, NormalizedBill

if TYPE_CHECKING:  # types only: the deterministic answers never load the client or the SDK
    from gemini_client import GeminiClient, Prompt

QUESTION_IDS: tuple[str, ...] = tuple(f"Q{n}" for n in range(1, 13))
UNREADABLE = "The bill couldn't be read reliably, so this question can't be answered."


# ------------------------------------------------------------------ formatting


def number(value: Decimal, *, money: bool = False) -> str:
    """Thousands separators; printed digits are kept.

    For PKR amounts (``money=True``) one decimal place becomes two: 10.5 reads 10.50. Units and
    percentages keep their own digits (one decimal when computed).
    """
    text = format(value, ",f")
    if money and "." in text and len(text.rsplit(".", 1)[1]) == 1:
        return format(value.quantize(Decimal("0.01")), ",f")
    return text


def pkr(value: Decimal) -> str:
    return f"PKR {number(value, money=True)}"


def computed_pkr(value: Decimal) -> str:
    return pkr(calc.round_to(value, 2))


def units(value: Decimal) -> str:
    return f"{number(value)} unit" if value == 1 else f"{number(value)} units"


def computed_units(value: Decimal) -> str:
    return units(calc.round_to(value, 1))


def percent(value: Decimal) -> str:
    return f"{number(calc.round_to(value, 1))}%"


def it_is(keys: Sequence[object]) -> str:
    """``it is`` for one month, ``they are`` for several."""
    return "it is" if len(keys) == 1 else "they are"


def day(value: date) -> str:
    return f"{value.day} {calc.MONTH_NAMES[value.month - 1]} {value.year}"


def listing(items: Sequence[str]) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def months_text(keys: Sequence[str]) -> str:
    return listing([calc.month_text(k) for k in keys])


def difference(new: Decimal, base: Decimal, noun: Callable[[Decimal], str]) -> str:
    """``12 units more``, ``3 units fewer`` or ``no difference``, plus a percentage if defined."""
    delta = new - base
    if delta == 0:
        return "no difference"
    text = f"{noun(abs(delta))} {'more' if delta > 0 else 'fewer'}"
    pct = calc.percent_of(delta, base)
    return f"{text} ({percent(abs(pct))})" if pct is not None else text


def versus(new: Decimal, base: Decimal, noun: Callable[[Decimal], str], reference: str) -> str:
    """``the same as the average`` or ``5 units more (10.0%) than the average``."""
    if new == base:
        return f"the same as {reference}"
    return f"{difference(new, base, noun)} than {reference}"


def _missing(what: str, consequence: str) -> str:
    return f"The bill doesn't show {what}, so {consequence}."


def _negative_note(bill: ExtractedBill, norm: NormalizedBill, used: Iterable[Decimal]) -> str:
    """A qualification when any units used in a figure are printed negative (SPEC §10 keeps them).

    It does not say why they are negative, and it never changes a calculation.
    """
    if not any(v < 0 for v in used):
        return ""
    where = " on this net-metering bill" if _is_net_metered(bill, norm) else ""
    return (
        f" Some of the units used here are printed as negative figures{where}, so comparisons "
        "derived from them should not be read as gross electricity consumption."
    )


# ------------------------------------------------------------------ Q1


_EVIDENCE_TEXT = {
    "customer_type_nm": "the customer type is printed as NM",
    "net_metering_label": "a net-metering label is printed",
    "net_metering_benefit_line": "a net-metering benefit line is printed",
    "import_export_registers": "import and export meter registers are printed",
}
_REGISTER_TEXT = {
    "none": "no meter register is shown",
    "single": "there is a single meter register",
    "time_of_use": "the registers are time-of-use (peak and off-peak), which is not net metering",
    "multiple": "there are several registers but no import and export pair",
}


def _is_net_metered(bill: ExtractedBill, norm: NormalizedBill) -> bool:
    """Whether Q1 reaches the net-metered verdict (the classification, unchanged)."""
    return (
        any(e in _EVIDENCE_TEXT for e in bill.net_metering_evidence)
        or bill.customer_type == "NM"
        or norm.register_kind == "net_metering"
    )


def _register_evidence_text(bill: ExtractedBill) -> str:
    """Describe only the import and export registers whose labels are actually printed."""
    labels = [(r.label or "").lower() for r in bill.registers]
    has_import = any("import" in label for label in labels)
    has_export = any("export" in label for label in labels)
    if has_import and has_export:
        return _EVIDENCE_TEXT["import_export_registers"]
    if has_import:
        return "an import meter register is printed"
    return "the meter registers are laid out as for a net-metered connection"


def q1(bill: ExtractedBill, norm: NormalizedBill) -> str:
    found = {e for e in bill.net_metering_evidence if e in _EVIDENCE_TEXT}
    if bill.customer_type == "NM":
        found.add("customer_type_nm")
    if _is_net_metered(bill, norm):
        # Registers are named as evidence only when the bill's own evidence lists them, or when
        # they are the only evidence there is; they are never added beside other evidence. Then
        # only the register labels actually printed are described.
        parts = [_EVIDENCE_TEXT[e] for e in _EVIDENCE_TEXT if e in found]
        if not found:
            parts = [_register_evidence_text(bill)]
        benefit = bill.printed_totals.net_metering_benefit
        extra = (
            f" The printed net-metering benefit is {pkr(benefit)}." if benefit is not None else ""
        )
        return f"This is a net-metered (solar) connection. Evidence: {listing(parts)}.{extra}"
    absent = [_REGISTER_TEXT.get(norm.register_kind, "")]
    if bill.customer_type:
        absent.append(f"the customer type is printed as {bill.customer_type}, not NM")
    return (
        "This appears to be a standard connection. The bill shows no net-metering label or "
        "benefit line, and no import and export register pair; "
        f"{listing([a for a in absent if a])}."
    )


# ------------------------------------------------------------------ Q2


def q2(bill: ExtractedBill, norm: NormalizedBill) -> str:
    pairs = calc.window_units(norm)
    top = calc.highest(pairs)
    if top is None:
        return _missing("units for any of the last 12 months", "the highest month can't be found")
    value, keys = top
    lead = f"The highest units in the last 12 months were {units(value)}, in {months_text(keys)}"
    text = lead + (" (a tie)." if len(keys) > 1 else ".")
    unusable = [k for k, v in pairs if v is None]
    if unusable:
        text += (
            f" No usable value is shown for {months_text(unusable)}, so {it_is(unusable)} excluded."
        )
    current = calc.current_units(bill, norm)
    month = calc.month_text(norm.current_month)
    if current is None:
        return (
            text
            + " "
            + _missing(
                f"units for the current month ({month})",
                "it can't be compared with the highest month",
            )
        )
    if current > value:
        return text + f" The current month, {month}, has {units(current)}, which would be higher."
    if current == value:
        return text + f" The current month, {month}, has {units(current)}, the same as that peak."
    return text + f" The current month, {month}, has {units(current)}, which doesn't change this."


# ------------------------------------------------------------------ Q3


def _fuel_lines(bill: ExtractedBill) -> list[str]:
    """The fuel-adjustment figures: no repeated line, and no line for a zero amount."""
    lines: list[str] = []

    def add(line: str, amount: Decimal) -> None:
        if amount != 0 and line not in lines:
            lines.append(line)

    for charge in bill.charges:
        if charge.type != "fpa":
            continue
        detail = ""
        if charge.units is not None and charge.rate is not None:
            detail = f" ({number(charge.units)} units at {number(charge.rate)})"
        add(f"{charge.label}: {pkr(charge.amount)}{detail}", charge.amount)
    if bill.printed_totals.total_fpa is not None:
        add(f"Total FPA: {pkr(bill.printed_totals.total_fpa)}", bill.printed_totals.total_fpa)
    tax_lines = [t for t in bill.taxes if any(tag in t.label.upper() for tag in ("FPA", "FCA"))]
    for t in tax_lines:
        add(f"{t.label} (itemised tax): {pkr(t.amount)}", t.amount)
    return lines


def q3(bill: ExtractedBill, norm: NormalizedBill) -> str:
    lines = _fuel_lines(bill)
    fuel = bill.fuel_adjustment
    if not lines:
        return _missing("a fuel adjustment (FPA or FCA) amount above 0", "no amount can be stated")
    text = "The bill shows these fuel adjustment figures: " + "; ".join(lines) + "."
    bill_month = calc.month_text(bill.bill_month)
    ref = fuel.reference_month if fuel else None
    if ref is None:
        return text + (
            f" The bill doesn't print the month the adjustment relates to; it is charged on the "
            f"{bill_month} bill."
        )
    text += (
        f" It relates to fuel used in {calc.month_text(ref)} (the reference month) and is "
        f"charged on the {bill_month} bill."
    )
    if fuel and fuel.source in ("urdu_note", "both"):
        text += " The reference month comes from the Urdu note on the bill."
    printed = fuel.reference_units if fuel else None
    history = calc.units_in(norm, ref)
    if printed is not None and printed != 0 and history is not None and printed != history:
        text += (
            f" The printed reference units ({number(printed)}) differ from the units in "
            f"{calc.month_text(ref)} in the history ({number(history)})."
        )
    return text


# ------------------------------------------------------------------ Q4


def _tier_span(tier: LateTier) -> str:
    if tier.window == "between" and tier.date_from and tier.date_to:
        return f"from {day(tier.date_from)} to {day(tier.date_to)}"
    if tier.window == "after" and tier.date_from:
        return f"after {day(tier.date_from)}"
    if tier.window != "until" and tier.date_to and not tier.date_from:
        return f"up to {day(tier.date_to)}"
    return "the date isn't legible on the bill"


def _later_tiers(norm: NormalizedBill, due: date) -> list[LateTier]:
    """The tiers that start after the due date, without a tier whose own dates contradict."""
    kept: list[LateTier] = []
    for t in norm.late_tiers:
        if t.window == "until":
            continue
        if t.date_from is not None and t.date_to is not None and t.date_from > t.date_to:
            continue  # conflicting dates
        if t.date_from is not None and t.date_from < due:
            continue
        if t.date_to is not None and t.date_to <= due:
            continue
        kept.append(t)
    return kept


def _later_line(tier: LateTier, within: Decimal) -> str | None:
    if tier.payable is None:
        if tier.surcharge is None:
            return None
        return f"{_tier_span(tier)}: surcharge {pkr(tier.surcharge)}"
    surcharge = tier.payable - within
    printed = tier.surcharge
    if printed is not None and abs(printed - surcharge) < 1:
        surcharge = printed  # within a rupee: the printed figure, and no "differs" note
    text = f"{_tier_span(tier)}: pay {pkr(tier.payable)} (surcharge {pkr(surcharge)})"
    if printed is not None and abs(printed - surcharge) >= 1:
        text += f"; the printed surcharge is {pkr(printed)}, so the printed figure differs"
    return text


def q4(bill: ExtractedBill, norm: NormalizedBill) -> str:
    due, within = bill.due_date, bill.payable_within_due_date
    tiers = [t for t in norm.late_tiers if t.surcharge is not None or t.payable is not None]
    if not tiers:
        return "The bill shows no late payment surcharge."
    payables = [t.payable for t in tiers if t.payable is not None]
    base = within if within is not None else (min(payables) if payables else None)
    if base is not None and (base <= 0 or (payables and all(p <= 0 for p in payables))):
        if base < 0:
            return (
                f"This bill is in credit by {pkr(abs(base))}; there is nothing to pay, so no "
                "late surcharge applies."
            )
        return "No late payment surcharge applies, because the payable amounts are not above 0."
    if due is None or within is None:
        # Without the due date and the amount due by it, the tiers can only be listed as printed.
        shown = [
            f"{_tier_span(t)}"
            + (f", surcharge {pkr(t.surcharge)}" if t.surcharge is not None else "")
            + (f", payable {pkr(t.payable)}" if t.payable is not None else "")
            for t in tiers
            if t.window != "until"
        ]
        if not shown:
            return "The bill shows no late payment surcharge."
        return (
            "The bill doesn't show both the due date and the amount payable by it, so the "
            "late payment amounts are listed as printed: " + "; ".join(shown) + "."
        )
    lead = f"By {day(due)}: pay {pkr(within)}, no surcharge."
    lines = [x for t in _later_tiers(norm, due) if (x := _later_line(t, within)) is not None]
    if not lines:
        return lead
    return lead + " If it isn't paid by then: " + "; ".join(lines) + "."


# ------------------------------------------------------------------ Q5


def q5(bill: ExtractedBill, norm: NormalizedBill) -> str:
    current = calc.current_units(bill, norm)
    last_key = norm.window_12[0]
    last = calc.units_in(norm, last_key)
    month, last_month = calc.month_text(norm.current_month), calc.month_text(last_key)
    if current is None or last is None:
        missing = f"the units for {month}" if current is None else f"the units for {last_month}"
        return _missing(missing, "the comparison with the same month last year can't be made")
    delta = current - last
    verdict = "Yes" if delta > 0 else "No"
    text = f"{verdict}. {month} has {units(current)} and {last_month} had {units(last)}: "
    if delta == 0:
        return text + "no difference."
    text += f"{units(abs(delta))} {'more' if delta > 0 else 'fewer'}"
    pct = calc.percent_of(delta, last)
    if pct is None:
        return text + f"; a percentage isn't given because {last_month} shows {number(last)} units."
    return text + f", about {percent(abs(pct))} {'higher' if delta > 0 else 'lower'}."


# ------------------------------------------------------------------ Q6


def q6(bill: ExtractedBill, norm: NormalizedBill) -> str:
    values = [v for _, v in calc.window_units(norm) if v is not None]
    average = calc.mean(values)
    if average is None:
        return _missing("units for the previous 12 months", "no average can be given")
    basis = (
        "the 12 months before this one"
        if len(values) == 12
        else f"the {len(values)} of the previous 12 months shown"
    )
    text = f"The average monthly units over {basis} is {computed_units(average)}."
    current = calc.current_units(bill, norm)
    month = calc.month_text(norm.current_month)
    if current is None:
        return (
            text
            + f" The bill doesn't show units for {month}, so no comparison is made."
            + _negative_note(bill, norm, values)
        )
    return (
        text
        + (
            f" {month} has {units(current)}, which is "
            f"{versus(current, average, computed_units, 'the average')}. "
            "The current month is not part of the average."
        )
        + _negative_note(bill, norm, [*values, current])
    )


# ------------------------------------------------------------------ Q7


def q7(bill: ExtractedBill, norm: NormalizedBill) -> str:
    summer = calc.season_keys(norm, calc.SUMMER)
    winter = calc.season_keys(norm, calc.WINTER)
    s_total, s_n = calc.total_and_count(norm, summer)
    w_total, w_n = calc.total_and_count(norm, winter)
    if s_n == 0 or w_n == 0:
        gone = "summer (June to August)" if s_n == 0 else "winter (December to February)"
        return _missing(
            f"usable units for {gone} in the 12 months before this bill",
            "no comparison can be made",
        )
    s_avg, w_avg = s_total / s_n, w_total / w_n
    usable_summer = [k for k in summer if calc.units_in(norm, k) is not None]
    usable_winter = [k for k in winter if calc.units_in(norm, k) is not None]
    note = _negative_note(
        bill,
        norm,
        [v for k in usable_summer + usable_winter if (v := calc.units_in(norm, k)) is not None],
    )
    text = (
        f"Summer (June to August) months used: {months_text(usable_summer)}; total "
        f"{units(s_total)}, average {computed_units(s_avg)}. Winter (December to February) "
        f"months used: {months_text(usable_winter)}; total {units(w_total)}, "
        f"average {computed_units(w_avg)}."
    )
    absent = [k for k in summer + winter if calc.units_in(norm, k) is None]
    if absent:
        text += (
            f" No usable value is shown for {months_text(absent)}, so the totals are not "
            "comparable and only the monthly averages are compared: "
        )
        gap = _season_gap(s_avg, w_avg, "per month", computed_units)
        return text + f"summer has {gap}." + note
    total = _season_gap(s_total, w_total, "in total")
    average = _season_gap(s_avg, w_avg, "per month on average", computed_units)
    return text + f" Summer minus winter: summer has {total}, and {average}." + note


def _season_gap(
    summer: Decimal, winter: Decimal, tail: str, noun: Callable[[Decimal], str] = units
) -> str:
    delta = summer - winter
    if delta == 0:
        return f"the same {tail}"
    return f"{noun(abs(delta))} {'more' if delta > 0 else 'fewer'} {tail}"


# ------------------------------------------------------------------ Q8


def _payment_seen_without_bill(norm: NormalizedBill, key: str) -> bool:
    usage = norm.months.get(key)
    return (
        usage is not None
        and usage.payment_cell == "amount"
        and usage.payment is not None
        and usage.bill is None
    )


def _payment_phrases(
    states: dict[str, calc.PaymentState], norm: NormalizedBill, wanted: Sequence[calc.PaymentState]
) -> list[str]:
    """One phrase per kind of finding, naming its months (a printed zero differs from a blank)."""
    phrases: list[str] = []
    for state in wanted:
        keys = [k for k, s in states.items() if s == state]
        if not keys:
            continue
        if state == "no_payment":
            phrases.append(f"the bill shows a payment of PKR 0 for {months_text(keys)}")
        elif state == "not_shown":
            phrases.append(f"no payment amount is printed for {months_text(keys)}")
        elif state == "unknown":
            # A printed payment beside an unreadable bill amount: the payment is legible, the
            # bill amount is not, so it cannot be judged against the bill.
            seen = [k for k in keys if _payment_seen_without_bill(norm, k)]
            for key in seen:
                phrases.append(
                    f"the bill amount for {calc.month_text(key)} isn't legible, so the payment "
                    f"of {pkr(norm.months[key].payment or Decimal(0))} shown can't be compared "
                    "with it"
                )
            rest = [k for k in keys if k not in seen]
            if rest:
                phrases.append(f"the payment is not legible for {months_text(rest)}")
        elif state == "no_usable_row":
            phrases.append(f"there is no usable history row for {months_text(keys)}")
        else:
            for key in keys:
                paid = norm.months[key].payment
                if paid is not None:
                    phrases.append(f"only {pkr(paid)} is shown as paid for {calc.month_text(key)}")
    return phrases


def q8(bill: ExtractedBill, norm: NormalizedBill) -> str:
    keys = calc.payment_keys(bill, norm)
    states = {k: calc.classify_payment(norm.months.get(k)) for k in keys}
    if not keys:
        return _missing("any payment history", "payments can't be judged")
    problems = _payment_phrases(states, norm, ("no_payment", "partial"))
    unclear = _payment_phrases(states, norm, ("not_shown", "unknown", "no_usable_row"))
    if problems:
        verdict = "No, not every bill is shown as paid: " + "; ".join(problems) + "."
    elif unclear:
        verdict = "I can't confirm that every bill was paid: " + "; ".join(unclear) + "."
    else:
        verdict = "Yes, every month shown is paid or had nothing due."
    detail = []
    for state, name in (("paid", "paid"), ("nothing_due", "nothing due")):
        found = [k for k, s in states.items() if s == state]
        if found:
            detail.append(f"{name}: {months_text(found)}")
    text = verdict + (f" ({'; '.join(detail)}.)" if detail else "")
    if problems and unclear:
        text += " Also unclear: " + "; ".join(unclear) + "."
    if bill.provider == "KE":
        text += f" The bill prints only {len(keys)} payment rows, so only those months are judged."
    return text + (
        " The bill doesn't show whether a later payment covered an earlier bill, and past due "
        "dates aren't printed, so nothing is said about paying on time."
    )


# ------------------------------------------------------------------ Q9


def _direction(new: Decimal, old: Decimal) -> str:
    return "up" if new > old else "down" if new < old else "unchanged"


def _last_three(bill: ExtractedBill, norm: NormalizedBill) -> list[tuple[str, Decimal]]:
    """``(month, units)`` for B-2, B-1 and the current month, skipping unusable months."""
    pairs = [(k, calc.units_in(norm, k)) for k in calc.previous_months(norm, 2)]
    pairs.append((norm.current_month, calc.current_units(bill, norm)))
    return [(k, v) for k, v in pairs if v is not None]


def q9(bill: ExtractedBill, norm: NormalizedBill) -> str:
    points = _last_three(bill, norm)
    if len(points) < 2:
        return _missing("units for at least two of the last three months", "no trend can be given")
    steps = [
        f"{calc.month_text(b[0])} {_direction(b[1], a[1])} to {units(b[1])} from {units(a[1])}"
        for a, b in pairwise(points)
    ]
    overall = _direction(points[-1][1], points[0][1])
    dirs = {_direction(b[1], a[1]) for a, b in pairwise(points)}
    mixed = "up" in dirs and "down" in dirs
    first, last = calc.month_text(points[0][0]), calc.month_text(points[-1][0])
    summary = f"Overall, units are {overall} from {first} to {last}"
    if mixed:
        summary += " (mixed: the steps go in different directions)"
    text = summary + ". Steps: " + "; ".join(steps) + "."
    if len(points) < 3:
        text += (
            " One of the three months has no usable units, so the trend covers the remaining pair."
        )
    return text + _negative_note(bill, norm, [v for _, v in points])


# ------------------------------------------------------------------ Q10 to Q12


def q10(bill: ExtractedBill, norm: NormalizedBill) -> str:
    next_month = calc.month_text(add_months(norm.current_month, 1))
    same_key = norm.window_12[1]
    ref = calc.units_in(norm, same_key)
    recent = [v for _, v in _last_three(bill, norm)]
    average = calc.mean(recent)
    if ref is None and average is None:
        return "Estimate: " + _missing(
            "usable units for last year or recent months", "next month can't be estimated"
        )
    if ref is None:
        assert average is not None
        return (
            f"Estimate: about {computed_units(average)} for {next_month}. Method: the average of "
            f"the {len(recent)} recent months with usable units, because the same month last year "
            f"({calc.month_text(same_key)}) isn't shown." + _negative_note(bill, norm, recent)
        )
    text = (
        f"Estimate: about {units(ref)} for {next_month}. Method: the same month last year, "
        f"{calc.month_text(same_key)}."
    )
    if average is not None:
        text += (
            f" As a cross-check, the average of the last {len(recent)} months is "
            f"{computed_units(average)}, which is "
            f"{versus(average, ref, computed_units, 'that figure')}; "
            "the larger the gap, the less certain the estimate."
        )
    return text + _negative_note(bill, norm, [ref, *recent])


def _carries_balances(bill: ExtractedBill, norm: NormalizedBill, keys: Sequence[str]) -> bool:
    short = any(
        (u := norm.months.get(k)) is not None
        and u.payment_cell == "amount"
        and u.payment is not None
        and u.bill is not None
        and u.payment < u.bill - calc.PAYMENT_TOLERANCE
        for k in keys
    )
    return short or (bill.arrears is not None and bill.arrears != 0)


_CARRIED = (
    " Printed bills may include carried balances (less paid than billed, or arrears on this "
    "bill), so this average can overstate the cost."
)
_CARRIED_ONE = (
    " This printed bill may include carried balances (less paid than billed, or arrears on "
    "this bill)."
)


def q11(bill: ExtractedBill, norm: NormalizedBill) -> str:
    amounts = calc.bill_amounts(norm, norm.window_12)
    average = calc.mean(a for _, a in amounts)
    if average is None:
        return "Estimate: " + _missing(
            "printed bill amounts for previous months", "no monthly figure can be given"
        )
    text = (
        f"Estimate: about {computed_pkr(average)} per month. Method: the average of the "
        f"{len(amounts)} printed bill amounts for {months_text([k for k, _ in amounts])}; the "
        "current bill is not included."
    )
    odd = [k for k, a in amounts if a <= 0]
    if odd:
        text += f" Zero or negative bills are included as printed ({months_text(odd)})."
    if bill.provider == "KE":
        text += (
            " For this bill only the months in its payment table are available; they are "
            "consecutive and may be seasonal."
        )
    if _carries_balances(bill, norm, norm.window_12):
        text += _CARRIED
    return text


def q12(bill: ExtractedBill, norm: NormalizedBill) -> str:
    parts: list[str] = []
    current = bill.current_bill
    month = calc.month_text(norm.current_month)
    if current is not None:
        parts.append(
            f"Estimate: if 'last month' means this bill's month ({month}), the bill would be "
            f"roughly {pkr(current)}, the current bill amount."
        )
        if gap := _gap_text_q12(bill):
            parts.append(gap)
    else:
        parts.append(
            "Estimate: "
            + _missing(f"a current bill amount for {month}", "that reading can't be estimated")
        )
    prev_key = calc.previous_months(norm, 1)[0]
    usage = norm.months.get(prev_key)
    if usage is not None and usage.bill is not None and usage.units is not None:
        text = (
            f"If 'last month' means {calc.month_text(prev_key)}, you used {units(usage.units)} "
            f"and were billed {pkr(usage.bill)}."
        )
        if _carries_balances(bill, norm, [prev_key]) or (
            bill.arrears is not None and bill.arrears != 0
        ):
            text += _CARRIED_ONE
        text += _negative_note(bill, norm, [usage.units])
        parts.append(text)
    else:
        parts.append(
            f"The bill doesn't show both units and a printed bill for {calc.month_text(prev_key)}, "
            "so that reading isn't available."
        )
    return " ".join(parts)


def _gap_text_q12(bill: ExtractedBill) -> str:
    current, payable = bill.current_bill, bill.payable_within_due_date
    if current is None or payable is None:
        return (
            "The payable amount isn't fully shown, so the gap to the current bill isn't explained."
        )
    totals = bill.printed_totals
    named: list[tuple[str, Decimal | None]]
    if bill.provider == "KE":
        named = [("previous dues", totals.previous_dues)]
    elif bill.is_lesco_old_layout:
        named = [("total FPA", totals.total_fpa), ("arrears", bill.arrears)]
    else:
        named = [
            ("arrears", bill.arrears), ("installment", totals.installment),
            ("adjustments", totals.adjustments), ("W.E credit", totals.we_credit),
            ("lock open credit", totals.lock_open_credit), ("total FPA", totals.total_fpa),
        ]  # fmt: skip
    present = [(n, v) for n, v in named if v is not None and v != 0]
    gap = payable - current
    if gap == 0:
        return ""  # nothing to explain
    explained = sum((v for _, v in present), Decimal(0))
    lead = (
        f"The amount payable by the due date is {pkr(payable)}; the difference from the current "
        f"bill is {pkr(gap)}"
    )
    if present:
        shown = listing([f"{n} {pkr(v)}" for n, v in present])
        base = f"{lead}, and the printed components are {shown}."
        if abs(explained - gap) > calc.PAYMENT_TOLERANCE:
            base += " These components don't fully explain the difference."
    else:
        base = f"{lead}, and no printed component explains it."
    return base + (
        " Arrears, installments and adjustments don't depend on consumption, so they are left "
        "out of the rough figure; an installment may recur, and the bill doesn't show how many "
        "remain unless printed. The fuel adjustment changes every month."
    )


# ------------------------------------------------------------------ entry points

_QUESTIONS: dict[str, Callable[[ExtractedBill, NormalizedBill], str]] = {
    "Q1": q1, "Q2": q2, "Q3": q3, "Q4": q4, "Q5": q5, "Q6": q6,
    "Q7": q7, "Q8": q8, "Q9": q9, "Q10": q10, "Q11": q11, "Q12": q12,
}  # fmt: skip


def answer(question_id: str, bill: ExtractedBill, norm: NormalizedBill) -> str:
    """The deterministic answer to one question. Raises ``KeyError`` for an unknown ID."""
    return _QUESTIONS[question_id](bill, norm)


def answer_all(bill: ExtractedBill, norm: NormalizedBill) -> dict[str, str]:
    """Answers for Q1 to Q12 keyed by question ID."""
    return {qid: answer(qid, bill, norm) for qid in QUESTION_IDS}


def unreadable_answers() -> dict[str, str]:
    """The answer set for a bill that could not be read (§13.4)."""
    return dict.fromkeys(QUESTION_IDS, UNREADABLE)


# ------------------------------------------------------------------ free-form answer (SPEC §9.3)

#: Implementation decision: the SPEC states no maximum question length.
MAX_QUESTION_CHARS = 500
FACT_THRESHOLDS: tuple[int, ...] = (100, 200, 300)
FREEFORM_PROMPT_PATH = SOURCE_DIR / "prompts" / "freeform.md"


class FreeformError(PearlSenseError):
    """A free-form question that cannot be sent: empty, too long or an unwritten prompt."""


@dataclass(frozen=True)
class FreeformAnswer:
    """A model-written answer with the prompt that produced it. Never written to a CSV."""

    text: str
    prompt_version: str
    prompt_sha256: str
    record_id: str


def _plain(value: Decimal | None) -> str | None:
    return None if value is None else format(value, "f")


def build_facts(bill: ExtractedBill, norm: NormalizedBill) -> dict[str, Any]:
    """The facts table for the free-form prompt (SPEC §9.3), calculated by code, no model.

    Amounts are plain digit strings (JSON null when the bill does not give the figure):
    - ``tax_share_of_current_bill_percent``: all tax lines summed over the current bill, rounded
      to 0.1; null without tax lines or unless the current bill is greater than 0.
    - ``charges_by_type``: charge line amounts summed per type.
    - ``payable``: payable by the due date, after it, and the late tiers as printed.
    - ``w12_units``: minimum, maximum (with their months) and average of the usable units of the
      12 months before the bill month (the Q2 and Q6 window); the average is rounded to 0.1.
    - ``w12_months_above``: for each of 100, 200 and 300, the W12 months whose units are
      strictly greater than the threshold. Implementation decision: SPEC §9.3 lists "months
      above 100/200/300 units" without a window, so the preceding W12 window is used.
    """
    current = bill.current_bill
    share = (
        calc.percent_of(sum((t.amount for t in bill.taxes), Decimal(0)), current)
        if bill.taxes and current is not None
        else None
    )
    by_type: dict[str, Decimal] = {}
    for charge in bill.charges:
        by_type[charge.type] = by_type.get(charge.type, Decimal(0)) + charge.amount
    pairs = calc.window_units(norm)
    usable = [(k, v) for k, v in pairs if v is not None]
    top = calc.highest(pairs)
    low = min((v for _, v in usable), default=None)
    average = calc.mean(v for _, v in usable)
    return {
        "tax_share_of_current_bill_percent": (
            None if share is None else _plain(calc.round_to(share, 1))
        ),
        "charges_by_type": {k: _plain(v) for k, v in by_type.items()},
        "payable": {
            "within_due_date": _plain(bill.payable_within_due_date),
            "after_due_date": _plain(bill.payable_after_due_date),
            "late_tiers": [
                {
                    "window": t.window,
                    "date_from": t.date_from.isoformat() if t.date_from else None,
                    "date_to": t.date_to.isoformat() if t.date_to else None,
                    "surcharge": _plain(t.surcharge),
                    "percent": _plain(t.percent),
                    "payable": _plain(t.payable),
                }
                for t in bill.late_tiers
            ],
        },
        "w12_units": {
            "months_with_units": len(usable),
            "minimum": _plain(low),
            "minimum_months": [k for k, v in usable if v == low] if low is not None else [],
            "maximum": _plain(top[0]) if top else None,
            "maximum_months": top[1] if top else [],
            "average": None if average is None else _plain(calc.round_to(average, 1)),
        },
        "w12_months_above": {
            str(limit): [k for k, v in usable if v > limit] for limit in FACT_THRESHOLDS
        },
    }


def _check_flags(checks: Sequence[CheckResult], norm: NormalizedBill) -> dict[str, Any]:
    flagged = [{"id": c.id, "detail": c.detail} for c in checks if c.status == "flag"]
    return {
        "flagged_checks": flagged,
        "checks_passed": sum(c.status == "pass" for c in checks),
        "checks_not_applicable": sum(c.status == "n/a" for c in checks),
        "normalization_flags": list(norm.flags),
    }


def _pretty_facts(facts: dict[str, Any]) -> dict[str, Any]:
    """The facts table with every PKR amount formatted as the answers print it."""

    def money(value: str | None) -> str | None:
        return None if value is None else pkr(Decimal(value))

    payable = facts["payable"]
    out = dict(facts)
    out["charges_by_type"] = {k: money(v) for k, v in facts["charges_by_type"].items()}
    out["payable"] = {
        "within_due_date": money(payable["within_due_date"]),
        "after_due_date": money(payable["after_due_date"]),
        "late_tiers": [
            {**t, "surcharge": money(t["surcharge"]), "payable": money(t["payable"])}
            for t in payable["late_tiers"]
        ],
    }
    return out


_LIST_MARKER = re.compile(r"^\s*(?:[-*\u2022]|\d+[.)])\s+", re.MULTILINE)


def plain_text(text: str) -> str:
    """A model answer as plain sentences: list markers and emphasis marks removed."""
    stripped = _LIST_MARKER.sub("", text).replace("**", "").replace("__", "")
    return " ".join(stripped.split())


def render_freeform_context(
    question: str,
    bill: ExtractedBill,
    norm: NormalizedBill,
    answers: dict[str, str],
    checks: Sequence[CheckResult],
) -> str:
    """The sections that follow the prompt: only validated objects and code-built answers.

    Raises ``FreeformError`` for an empty or over-long question. Pure; sends nothing.
    """
    text = question.strip()
    if not text:
        raise FreeformError("the question is empty")
    if len(text) > MAX_QUESTION_CHARS:
        raise FreeformError(f"the question is longer than {MAX_QUESTION_CHARS} characters")
    standard = {qid: answers[qid] for qid in QUESTION_IDS if qid in answers}
    facts = _pretty_facts(build_facts(bill, norm))
    return "\n\n".join(
        [
            f"QUESTION\n{text}",
            f"BILL (JSON)\n{bill.model_dump_json()}",
            f"STANDARD ANSWERS (Q1 to Q12)\n{json.dumps(standard, ensure_ascii=False)}",
            f"CHECK FLAGS (JSON)\n{json.dumps(_check_flags(checks, norm))}",
            f"FACTS (JSON)\n{json.dumps(facts, ensure_ascii=False)}",
        ]
    )


def load_freeform_prompt(path: Path = FREEFORM_PROMPT_PATH) -> Prompt:
    """The written free-form prompt; the version-0 placeholder is refused."""
    from extractor import _require_written  # imported when used: see the module-level note
    from gemini_client import load_prompt

    return _require_written(load_prompt(path), path)


def answer_freeform(
    question: str,
    bill: ExtractedBill,
    norm: NormalizedBill,
    answers: dict[str, str],
    checks: Sequence[CheckResult],
    client: GeminiClient,
    *,
    prompt: Prompt | None = None,
    bill_request_id: str | None = None,
    run_id: str = "",
    sleep: Callable[[float], None] = time.sleep,
) -> FreeformAnswer:
    """One model call for a typed question (SPEC §9.3); separate from the Q1 to Q12 answers.

    The model sees only the question, the validated bill JSON, the 12 answers, the check flags
    and the facts table, never an image or raw model text. Transient errors are retried within
    the §9.6 bound (1 + len(BACKOFF_SECONDS) attempts); the answer is not cached. Raises
    ``FreeformError`` before any request for a bad question, and ``ModelError`` on failure.
    """
    from extractor import BACKOFF_SECONDS  # imported when used: the client and SDK load here
    from gemini_client import TransientModelError

    content = render_freeform_context(question, bill, norm, answers, checks)
    written = prompt if prompt is not None else load_freeform_prompt()
    parent: str | None = None
    for attempt in range(1, len(BACKOFF_SECONDS) + 2):
        try:
            result = client.generate_text(
                written, content, bill_request_id=bill_request_id, run_id=run_id,
                parent_record_id=parent, attempt=attempt,
            )  # fmt: skip
        except TransientModelError as exc:
            if attempt > len(BACKOFF_SECONDS):
                final = ModelError(f"{exc} (gave up after {attempt} attempts)")
                final.kind, final.note = exc.kind, exc.note
                final.retry_after, final.record_id = exc.retry_after, exc.record_id
                raise final from None
            parent = exc.record_id or parent
            sleep(exc.retry_after if exc.retry_after is not None else BACKOFF_SECONDS[attempt - 1])
            continue
        text = result.text.strip()
        if not text:
            empty = ModelError("the model returned no answer")
            empty.kind = "empty"
            raise empty
        return FreeformAnswer(text, written.version, written.sha256, result.record_id)
    raise AssertionError("unreachable")  # pragma: no cover
