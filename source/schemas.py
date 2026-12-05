"""Strict data models for one bill (SPEC §7.1, §7.3).

``ExtractedBill`` is the authoritative local validation of what the model
reads: Level 1 fields plus the internal fields Level 2 needs. Amounts arrive as
digit strings and become ``Decimal`` only after a pattern check, so printed
precision is never lost to floats. ``Level1Bill`` is the 18-key output shape;
only ``level1.project`` builds it. Validation rejects, it never repairs.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Annotated, Any, Literal, Self

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

Provider = Literal["KE", "LESCO", "IESCO"]
ChargeType = Literal[
    "energy", "fixed", "fpa", "quarterly_adjustment", "surcharge", "meter_rent", "subsidy", "other"
]
TaxType = Literal["gst", "electricity_duty", "income_tax", "municipal_tax", "other_tax"]
Cell = Literal["amount", "blank", "unreadable"]
Evidence = Literal[
    "customer_type_nm",
    "net_metering_label",
    "net_metering_benefit_line",
    "import_export_registers",
    "credit_cr_amount",
    "negative_history_units",
]
Note = Literal[
    "handwriting_present",
    "stamp_overlaps_values",
    "history_row_obscured",
    "image_tilted",
    "low_resolution",
    "area_redacted",
    "urdu_fpa_note_present",
]

_AMOUNT_RE = re.compile(r"^-?\d+(\.\d+)?$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def parse_amount(value: object) -> Decimal:
    """Accept a plain digit string (or an existing finite Decimal); reject all else.

    Floats, ints, commas, currency labels and exponents are refused on purpose:
    the model must return the amount exactly as printed.
    """
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("amount must be finite")
        return value
    if not isinstance(value, str) or not _AMOUNT_RE.match(value):
        raise ValueError("amount must be a digit string such as '1243' or '-370.76'")
    try:
        return Decimal(value)
    except InvalidOperation as exc:  # pragma: no cover - the pattern already guarantees validity
        raise ValueError("amount is not a number") from exc


def parse_iso_date(value: object) -> date:
    """Accept ``YYYY-MM-DD`` strings naming a real calendar date, or a ``date``."""
    if isinstance(value, date):
        return value
    if not isinstance(value, str) or not _DATE_RE.match(value):
        raise ValueError("date must be a string in YYYY-MM-DD form")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError("date is not a real calendar date") from exc


Amount = Annotated[Decimal, BeforeValidator(parse_amount)]
IsoDate = Annotated[date, BeforeValidator(parse_iso_date)]
YearMonth = Annotated[str, StringConstraints(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")]
Label = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9 .,:;()/%&+'\-]{1,60}$")]
MonthLabel = Annotated[
    str, StringConstraints(pattern=r"^[A-Za-z]{3}[ \-']?(\d{2}|\d{4})?$|^\d{2}/\d{2}$")
]
Tariff = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9()\- ]{1,20}$")]
CustomerType = Annotated[str, StringConstraints(pattern=r"^[A-Z]{1,6}$")]
Status = Annotated[str, StringConstraints(pattern=r"^[A-Z]{1,4}$")]


class Strict(BaseModel):
    """Base: unknown keys rejected, no type coercion, immutable."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class MeterRegister(Strict):
    """One printed meter register; ``label`` is None when unlabelled."""

    label: Label | None
    previous: Amount | None
    current: Amount | None
    units: Amount | None
    multiplier: Amount | None


class ChargeLine(Strict):
    """A charge line; the amount has Level 1 sign rules applied (subsidy and CR negative)."""

    type: ChargeType
    label: Label
    amount: Amount
    units: Amount | None
    rate: Amount | None


class TaxLine(Strict):
    """A tax line, classified by its section rather than its name."""

    type: TaxType
    label: Label
    amount: Amount


class PrintedTotals(Strict):
    """Printed subtotals that are not Level 1 fields; each is None when not printed."""

    total_electricity_charges: Amount | None
    subsidies: Amount | None
    net_electricity_charges: Amount | None
    taxes_combined: Amount | None
    net_pct: Amount | None
    taxes_pct: Amount | None
    installment: Amount | None
    adjustments: Amount | None
    we_credit: Amount | None
    lock_open_credit: Amount | None
    total_fpa: Amount | None
    grand_total: Amount | None
    opening_balance: Amount | None
    payments_adjustment: Amount | None
    previous_dues: Amount | None
    net_metering_benefit: Amount | None
    outstanding_balance: Amount | None
    lesco_charges_total: Amount | None
    govt_charges_total: Amount | None


class LateTier(Strict):
    """One late-payment window; ``percent`` only when printed (KE 5% and 10%)."""

    window: Literal["until", "between", "after"]
    date_from: IsoDate | None
    date_to: IsoDate | None
    surcharge: Amount | None
    percent: Amount | None
    payable: Amount | None


class FuelAdjustment(Strict):
    """Fuel adjustment details: the consumption month it relates to, units and rate."""

    reference_month: YearMonth | None
    reference_units: Amount | None
    rate: Amount | None
    source: Literal["english_line", "urdu_note", "both"] | None


class HistoryRow(Strict):
    """One consumption-history row; a printed 0 and a blank payment cell differ (H4)."""

    label: MonthLabel
    units: Amount | None
    bill: Amount | None
    payment_cell: Cell
    payment: Amount | None
    status: Status | None

    @model_validator(mode="after")
    def _payment_matches_cell(self) -> Self:
        if (self.payment is not None) != (self.payment_cell == "amount"):
            raise ValueError("payment must be set exactly when payment_cell is 'amount'")
        return self


class PaymentRow(Strict):
    """One KE 'Billing & Payment History' row (only three are printed)."""

    label: MonthLabel
    billed: Amount | None
    paid_on: IsoDate | None
    payment: Amount | None


class ExtractedBill(Strict):
    """Everything read from one bill. Every key is required; absent values are null."""

    provider: Provider
    tariff: Tariff | None
    customer_type: CustomerType | None
    sanctioned_load_kw: Amount | None
    bill_month: YearMonth
    reading_date: IsoDate | None
    issue_date: IsoDate | None
    due_date: IsoDate | None
    registers: Annotated[list[MeterRegister], Field(max_length=8)]
    units_consumed: Amount | None
    charges: Annotated[list[ChargeLine], Field(max_length=20)]
    total_charges: Amount | None
    taxes: Annotated[list[TaxLine], Field(max_length=20)]
    total_taxes: Amount | None
    current_bill: Amount | None
    arrears: Amount | None
    payable_within_due_date: Amount | None
    payable_after_due_date: Amount | None
    printed_totals: PrintedTotals
    late_tiers: Annotated[list[LateTier], Field(max_length=4)]
    fuel_adjustment: FuelAdjustment | None
    history: Annotated[list[HistoryRow], Field(max_length=13)]
    payment_history: Annotated[list[PaymentRow], Field(max_length=13)]
    net_metering_evidence: list[Evidence]
    notes: list[Note]

    @property
    def is_disco_new_template(self) -> bool:
        """IESCO/LESCO new template: prints 'Total Electricity Charges' (A1 mapping applies)."""
        return (
            self.provider in ("IESCO", "LESCO")
            and self.printed_totals.total_electricity_charges is not None
        )

    @property
    def is_lesco_old_layout(self) -> bool:
        """LESCO old layout: prints separate LESCO and GOVT charge columns."""
        return self.provider == "LESCO" and self.printed_totals.lesco_charges_total is not None


class Level1Charge(Strict):
    """A Level 1 charge: only type and amount leave the system (labels stay internal)."""

    type: ChargeType
    amount: Amount


class Level1Tax(Strict):
    """A Level 1 tax: only type and amount."""

    type: TaxType
    amount: Amount


class Level1Bill(Strict):
    """The 18-key Level 1 shape (SPEC §2.2), in the organizers' key order."""

    provider: Provider | None
    tariff: Tariff | None
    sanctioned_load_kw: Amount | None
    bill_month: YearMonth | None
    reading_date: IsoDate | None
    issue_date: IsoDate | None
    due_date: IsoDate | None
    previous_reading: Amount | None
    current_reading: Amount | None
    units_consumed: Amount | None
    charges: list[Level1Charge]
    total_charges: Amount | None
    taxes: list[Level1Tax]
    total_taxes: Amount | None
    current_bill: Amount | None
    arrears: Amount | None
    payable_within_due_date: Amount | None
    payable_after_due_date: Amount | None

    def to_dict(self) -> dict[str, Any]:
        """Plain ordered dict: dates as ISO strings, amounts as Decimal, lists of type/amount."""
        out: dict[str, Any] = {}
        for name in type(self).model_fields:
            value = getattr(self, name)
            if isinstance(value, date):
                value = value.isoformat()
            elif isinstance(value, list):
                value = [{"type": item.type, "amount": item.amount} for item in value]
            out[name] = value
        return out


class MonthUsage(Strict):
    """One month's usage joined from the history table and, for KE, the payment table."""

    units: Amount | None
    bill: Amount | None
    payment_cell: Cell
    payment: Amount | None
    status: Status | None
    billed: Amount | None
    paid_on: IsoDate | None


RegisterKind = Literal["none", "single", "time_of_use", "net_metering", "multiple"]


class NormalizedBill(Strict):
    """Code-built view of a bill for Level 2 and checks; never sent to the model."""

    current_month: YearMonth
    window_12: list[YearMonth]
    months: dict[YearMonth, MonthUsage]
    single_register: MeterRegister | None
    register_kind: RegisterKind
    history_layout: Literal["disco_12", "ke_13"]
    late_tiers: list[LateTier]
    flags: list[str]


# --------------------------------------------------------------------------- Gemini schema

#: The only JSON Schema keywords the generated Gemini schema may use (SPEC §7.2).
GEMINI_SCHEMA_KEYWORDS: frozenset[str] = frozenset(
    {
        "type",
        "title",
        "description",
        "properties",
        "required",
        "additionalProperties",
        "enum",
        "format",
        "minimum",
        "maximum",
        "items",
        "prefixItems",
        "minItems",
        "maxItems",
    }
)

_AMOUNT_HINT = (
    "Digits exactly as printed: optional leading minus, optional decimal point, "
    "no commas, spaces or currency."
)
_PATTERN_HINTS = {
    r"^\d{4}-(0[1-9]|1[0-2])$": "Format YYYY-MM.",
    r"^[A-Za-z]{3}[ \-']?(\d{2}|\d{4})?$|^\d{2}/\d{2}$": "Month label exactly as printed.",
}


def _is_amount(options: list[dict[str, Any]]) -> bool:
    types = [o.get("type") for o in options if o.get("type") != "null"]
    return sorted(t for t in types if isinstance(t, str)) == ["number", "string"]


def _describe(node: dict[str, Any], extra: str) -> None:
    node["description"] = f"{node['description']} {extra}" if "description" in node else extra


def _convert(node: dict[str, Any], defs: dict[str, Any]) -> dict[str, Any]:
    """Convert one Pydantic JSON-schema node to the Gemini subset (no refs, no pattern)."""
    if "$ref" in node:
        return _convert(defs[node["$ref"].rsplit("/", 1)[-1]], defs)
    options = node.get("anyOf")
    if options is not None:
        nullable = any(o.get("type") == "null" for o in options)
        if _is_amount(options):
            out: dict[str, Any] = {"type": ["string", "null"] if nullable else "string"}
            _describe(out, _AMOUNT_HINT)
            return out
        inner = [_convert(o, defs) for o in options if o.get("type") != "null"]
        if len(inner) != 1:
            raise ValueError("unsupported union in the extraction model")
        out = dict(inner[0])
        if nullable:
            kind = out["type"]
            out["type"] = [kind, "null"] if isinstance(kind, str) else [*kind, "null"]
            if "enum" in out:
                out["enum"] = [*out["enum"], None]
        return out

    out = {}
    if "type" in node:
        out["type"] = node["type"]
    for key in ("enum", "format", "minimum", "maximum", "minItems", "maxItems"):
        if key in node:
            out[key] = node[key]
    if node.get("type") == "object":
        props = node["properties"]
        out["properties"] = {name: _convert(sub, defs) for name, sub in props.items()}
        out["required"] = list(props)  # every key is required: absent values are null (§7.2)
        out["additionalProperties"] = False
    elif node.get("type") == "array":
        out["items"] = _convert(node["items"], defs)
    elif "description" in node:
        out["description"] = node["description"]
    if "pattern" in node:
        _describe(out, _PATTERN_HINTS.get(node["pattern"], f"Must match {node['pattern']}"))
    return out


def gemini_response_schema() -> dict[str, Any]:
    """The response schema derived from ``ExtractedBill`` (SPEC §7.2), a fresh dict each call.

    Nested models are inlined, nullable values become type arrays, every key is required,
    amounts are strings, and ``pattern``/length constraints are dropped (restated in
    descriptions; Pydantic enforces them locally). Only ``GEMINI_SCHEMA_KEYWORDS`` appear.
    """
    raw = ExtractedBill.model_json_schema()
    return _convert(raw, raw.get("$defs", {}))
