"""Plain-language text for every arithmetic check (UI wording only; the checks are unchanged).

``CHECK_TEXT`` holds, per check ID, the Pass sentence, the Not applicable reasons and the Flag
sentences. A flag sentence is chosen by matching the comparison that failed (the check's own detail
line) and is filled with the two figures in plain units: ``{l}`` is what the bill's figures work
out to, ``{r}`` is what the bill prints. Matching parts of a check are never shown.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Final, Literal, TypedDict

Kind = Literal["money", "units", "pct"]
EN_DASH: Final = "\N{EN DASH}"
LAYOUT_DETAIL: Final = "not applicable to this layout"
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")

# (pattern of the failing comparison's detail, kind of the two figures, sentence)
FlagRule = tuple[str, Kind, str]


class CheckText(TypedDict):
    passed: str
    na: str
    na_layout: str
    flag: list[FlagRule]
    flag_other: str


_NEWER = "This check is for the newer bill layout."
_OLDER = "This check is for the older LESCO bill layout."
_KE = "This check is for K-Electric bills."
_NOT_LAYOUT = "This check does not apply to this bill's layout."

CHECK_TEXT: Final[dict[str, CheckText]] = {
    "C1": {
        "passed": "Each late-payment amount is the amount due by the due date plus its surcharge.",
        "na": "Nothing is payable by the due date, or the bill prints no amount after it.",
        "na_layout": _NOT_LAYOUT,
        "flag": [
            (
                r"^tier (?P<window>\w+) payable - within$",
                "money",
                "The late surcharge{span} is printed as {r}, but the amounts work out to {l}.",
            )
        ],
        "flag_other": "A late surcharge on the bill does not match the amounts printed with it.",
    },
    "C2": {
        "passed": "The amount payable after the due date matches the highest late-payment amount.",
        "na": "The bill prints no amount after the due date, or no late-payment amounts.",
        "na_layout": _NOT_LAYOUT,
        "flag": [
            (
                r"^payable after vs highest tier$",
                "money",
                "The amount payable after the due date is printed as {l}, but the highest "
                "late-payment amount on the bill is {r}.",
            )
        ],
        "flag_other": "The amount payable after the due date does not match the late amounts.",
    },
    "C3": {
        "passed": "The meter readings give the same units the bill prints.",
        "na": "This bill does not print a single meter reading with its units.",
        "na_layout": _NOT_LAYOUT,
        "flag": [
            (
                r"^register units$",
                "units",
                "The meter readings give {l}, but the bill prints {r} used.",
            )
        ],
        "flag_other": "The meter readings do not give the units the bill prints.",
    },
    "C4": {
        "passed": "Charge lines add up to the printed total.",
        "na": "The bill prints no charge lines, or no total to compare them with.",
        "na_layout": _NOT_LAYOUT,
        "flag": [
            (
                r"^sum of charges$",
                "money",
                "Adding the charge lines gives {l}, but the bill prints a total of {r}.",
            )
        ],
        "flag_other": "The charge lines do not add up to the printed total.",
    },
    "C5": {
        "passed": "Tax lines add up to the printed total.",
        "na": "The bill prints no tax lines, or no tax total to compare them with.",
        "na_layout": _NOT_LAYOUT,
        "flag": [
            (
                r"^sum of taxes$",
                "money",
                "Adding the tax lines gives {l}, but the bill prints total taxes of {r}.",
            )
        ],
        "flag_other": "The tax lines do not add up to the printed total.",
    },
    "C6": {
        "passed": "The reading, issue and due dates are in order.",
        "na": "The bill prints fewer than two dates to compare.",
        "na_layout": _NOT_LAYOUT,
        "flag": [
            (
                r"^date order: (?P<dates>.+)$",
                "money",
                "The dates on the bill are out of order: they should run from the meter reading "
                "to the issue date to the due date, but the bill shows {dates}.",
            )
        ],
        "flag_other": "The dates on the bill are not in order.",
    },
    "C7": {
        "passed": "The history table covers the last 12 months.",
        "na": "The bill prints no history table.",
        "na_layout": _NOT_LAYOUT,
        "flag": [
            (
                r"^no consumption history extracted$",
                "money",
                "No history table could be read from this bill.",
            ),
            (
                r"^missing \[(?P<months>.+?)\]$",
                "money",
                "The history table shows no reading for {months}.",
            ),
            (
                r"^flags \[.+\]$",
                "money",
                "Some entries in the history table look unclear or repeated.",
            ),
        ],
        "flag_other": "The history table does not cover the last 12 months clearly.",
    },
    "C8": {
        "passed": "The units behind the fuel adjustment match the history table.",
        "na": "This bill prints no fuel adjustment, or its month is not in the history table.",
        "na_layout": _NOT_LAYOUT,
        "flag": [
            (
                r"^FPA units vs (?P<month>\d{4}-\d{2})$",
                "units",
                "The fuel adjustment is based on {l}, but the history table shows {r} for {month}.",
            )
        ],
        "flag_other": "The units behind the fuel adjustment do not match the history table.",
    },
    "N1": {
        "passed": "Total charges less subsidies match the printed net charges.",
        "na": "The bill does not print the total and net charges to compare.",
        "na_layout": _NEWER,
        "flag": [
            (
                r"^total - subsidies vs net$",
                "money",
                "The total charges less subsidies come to {l}, but the bill prints net charges "
                "of {r}.",
            )
        ],
        "flag_other": "Total charges less subsidies do not match the printed net charges.",
    },
    "N2": {
        "passed": "Net charges plus taxes match the printed bill, and the shares add up to 100%.",
        "na": "The bill does not print the net charges, taxes or bill amount to compare.",
        "na_layout": _NEWER,
        "flag": [
            (
                r"^net \+ taxes vs current bill$",
                "money",
                "Net charges plus taxes come to {l}, but the bill prints a current bill of {r}.",
            ),
            (
                r"^net % \+ taxes %$",
                "pct",
                "The net and tax shares printed on the bill add up to {l}, not 100%.",
            ),
        ],
        "flag_other": "Net charges plus taxes do not match the printed bill.",
    },
    "N3": {
        "passed": "The current bill plus dues matches the printed grand total and amount due.",
        "na": "The bill does not print its current bill or grand total.",
        "na_layout": _NEWER,
        "flag": [
            (
                r"^bill \+ dues vs grand total$",
                "money",
                "The current bill plus arrears and other dues come to {l}, but the bill prints "
                "a grand total of {r}.",
            ),
            (
                r"^grand total vs payable within$",
                "money",
                "The grand total is printed as {l}, but the amount payable by the due date is {r}.",
            ),
        ],
        "flag_other": "The current bill plus dues does not match the printed grand total.",
    },
    "L1": {
        "passed": "The bill's charges add up to the amount payable by the due date.",
        "na": "The bill does not print the totals needed for this check.",
        "na_layout": _OLDER,
        "flag": [
            (
                r"^LESCO \+ govt totals vs payable within$",
                "money",
                "The electricity and government charges come to {l}, but the amount payable by "
                "the due date is {r}.",
            ),
            (
                r"^bill \+ FPA vs within$",
                "money",
                "The current bill plus the fuel adjustment come to {l}, but the amount payable "
                "by the due date is {r}.",
            ),
        ],
        "flag_other": "The bill's charges do not add up to the amount payable by the due date.",
    },
    "L2": {
        "passed": "The fuel adjustment adds up from its rate, its units and its taxes.",
        "na": "This bill prints no fuel adjustment to check.",
        "na_layout": _OLDER,
        "flag": [
            (
                r"^rate x units vs FPA$",
                "money",
                "The fuel adjustment rate times its units gives {l}, but the bill prints a fuel "
                "adjustment of {r}.",
            ),
            (
                r"^FPA \+ taxes on FPA vs total$",
                "money",
                "The fuel adjustment plus the taxes on it come to {l}, but the bill prints a "
                "total of {r}.",
            ),
        ],
        "flag_other": "The fuel adjustment does not add up.",
    },
    "K1": {
        "passed": "Each charge line equals its units times its rate.",
        "na": "No charge line on this bill prints both units and a rate.",
        "na_layout": _KE,
        "flag": [
            (
                r"^(?P<label>.+): units x rate$",
                "money",
                "For {label}, the units times the rate give {l}, but the bill prints {r}.",
            )
        ],
        "flag_other": "A charge line does not equal its units times its rate.",
    },
    "K2": {
        "passed": "Charges plus taxes match the printed bill, and the dues add up.",
        "na": "The bill does not print the charges, taxes or bill amount to compare.",
        "na_layout": _KE,
        "flag": [
            (
                r"^charges \+ taxes vs current bill$",
                "money",
                "Charges plus taxes come to {l}, but the bill prints a current bill of {r}.",
            ),
            (
                r"^opening \+ payments vs previous dues$",
                "money",
                "The opening balance plus payments come to {l}, but the bill prints previous "
                "dues of {r}.",
            ),
        ],
        "flag_other": "Charges plus taxes do not match the printed bill.",
    },
    "K3": {
        "passed": "The current bill plus previous dues matches the amount payable by the due date.",
        "na": "The bill does not print its current bill, previous dues or amount payable.",
        "na_layout": _KE,
        "flag": [
            (
                r"^bill \+ dues vs payable within$",
                "money",
                "The current bill plus previous dues come to {l}, but the amount payable by the "
                "due date is {r}.",
            ),
            (
                r"^credit balance (?P<balance>\S+): payable within (?P<within>\S+) is neither .*$",
                "money",
                "The bill is in credit, so nothing should be due, but it prints {within} as the "
                "amount payable by the due date.",
            ),
        ],
        "flag_other": "The current bill plus previous dues does not match the amount payable.",
    },
    "K4": {
        "passed": "Each late surcharge matches its percentage of the charges.",
        "na": "The bill prints no late-surcharge percentages to check.",
        "na_layout": _KE,
        "flag": [
            (
                r"^(?P<pct>\S+)% of charges vs surcharge$",
                "money",
                "A {pct}% late surcharge on the charges would be {l}, but the bill prints {r}.",
            )
        ],
        "flag_other": "A late surcharge does not match its percentage of the charges.",
    },
    "K5": {
        "passed": "The history chart has 13 bars and agrees with the printed units.",
        "na": "The bill prints no history chart to check.",
        "na_layout": _KE,
        "flag": [
            (
                r"^(?P<bars>\d+) bars of 13$",
                "money",
                "The history chart should show 13 months, but {bars} bars could be read.",
            ),
            (
                r"^last bar vs units$",
                "units",
                "The last bar of the history chart shows {l}, but the bill prints {r} used.",
            ),
            (
                r"^FCA units vs bar$",
                "units",
                "The fuel adjustment is based on {l}, but the history chart shows {r} for that "
                "month.",
            ),
        ],
        "flag_other": "The history chart does not agree with the printed figures.",
    },
}

_PART = re.compile(r"^(?P<what>.+?)(?:: (?P<l>\S+) != (?P<r>\S+))?$")


# ------------------------------------------------------------------ plain figures


def _decimal(text: str) -> Decimal | None:
    try:
        return Decimal(text)
    except InvalidOperation:
        return None


def money(text: str) -> str:
    value = _decimal(text)
    if value is None:
        return text
    body = f"{value:,.0f}" if value == value.to_integral_value() else f"{value:,.2f}"
    return f"PKR {body}"


def units(text: str) -> str:
    value = _decimal(text)
    if value is None:
        return text
    body = f"{value:,.0f}" if value == value.to_integral_value() else f"{value:,.1f}"
    return f"{body} {'unit' if body == '1' else 'units'}"


def percent(text: str) -> str:
    value = _decimal(text)
    if value is None:
        return text
    return f"{value.normalize():f}%"


_FIGURE = {"money": money, "units": units, "pct": percent}


def day_range(start: date | None, end: date | None) -> str:
    """ "29 Sep-1 Oct 2026" style; one date alone is "after 28 Sep 2026" / "up to 1 Oct 2026"."""
    if start and end:
        first = f"{start.day} {_MONTHS[start.month - 1]}"
        last = f"{end.day} {_MONTHS[end.month - 1]} {end.year}"
        if start.year != end.year:
            first = f"{first} {start.year}"
        if (start.month, start.year) == (end.month, end.year):
            first = str(start.day)
        return f"{first}{EN_DASH}{last}"
    if start:
        return f"after {start.day} {_MONTHS[start.month - 1]} {start.year}"
    if end:
        return f"up to {end.day} {_MONTHS[end.month - 1]} {end.year}"
    return ""


def one_day(text: str) -> str:
    try:
        d = date.fromisoformat(text)
    except ValueError:
        return text
    return f"{d.day} {_MONTHS[d.month - 1]} {d.year}"


def month_text(key: str) -> str:
    try:
        year, month = key.split("-")
        return f"{_MONTHS[int(month) - 1]} {year}"
    except (ValueError, IndexError):
        return key


def _tier_span(window: str, printed: str, bill: Any) -> str:
    """ " for 29 Sep-1 Oct 2026" for the tier whose printed surcharge is ``printed``, or nothing."""
    wanted = _decimal(printed)
    for tier in getattr(bill, "late_tiers", ()) or ():
        if tier.window == window and tier.surcharge == wanted:
            span = day_range(tier.date_from, tier.date_to)
            if not span:
                return ""
            return f" {span}" if span.startswith(("after", "up to")) else f" for {span}"
    return ""


# ------------------------------------------------------------------ the sentence for one check


def _flag_sentences(check_id: str, detail: str, bill: Any) -> list[str]:
    spec = CHECK_TEXT[check_id]
    sentences = []
    for part in detail.split("; "):
        found = _PART.match(part)
        if found is None:
            continue
        what, left, right = found["what"], found["l"], found["r"]
        whole = part if left is None else what
        for pattern, kind, sentence in spec["flag"]:
            hit = re.match(pattern, whole)
            if hit is None:
                continue
            fields: dict[str, str] = {k: v for k, v in hit.groupdict().items() if v is not None}
            if "bars" in fields and fields["bars"] == "13":
                break
            figure = _FIGURE[kind]
            fields["l"] = figure(left) if left is not None else ""
            fields["r"] = figure(right) if right is not None else ""
            if "window" in fields:
                fields["span"] = _tier_span(fields["window"], right or "", bill)
            if "month" in fields:
                fields["month"] = month_text(fields["month"])
            if "months" in fields:
                fields["months"] = ", ".join(
                    month_text(m.strip(" '\"")) for m in fields["months"].split(",")
                )
            if "dates" in fields:
                fields["dates"] = ", then ".join(
                    one_day(d.strip()) for d in fields["dates"].split("<=")
                )
            if "balance" in fields:
                fields["within"] = money(fields["within"])
            if "pct" in fields:
                fields["pct"] = percent(fields["pct"]).rstrip("%")
            sentences.append(sentence.format_map(_Blank(fields)))
            break
    return sentences


class _Blank(dict[str, str]):
    def __missing__(self, key: str) -> str:
        return ""


def describe(check_id: str, status: str, detail: str, bill: Any = None) -> str:
    """The plain sentence for one check result: Pass, Not applicable or Flag."""
    spec = CHECK_TEXT.get(check_id)
    if spec is None:
        return {
            "pass": "The figures agree.",
            "n/a": "This check does not apply to this bill.",
        }.get(status, "Two figures on the bill do not agree.")
    if status == "pass":
        return spec["passed"]
    if status == "n/a":
        return spec["na_layout"] if detail == LAYOUT_DETAIL else spec["na"]
    return " ".join(_flag_sentences(check_id, detail, bill)) or spec["flag_other"]
