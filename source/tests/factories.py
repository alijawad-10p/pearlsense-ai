"""Synthetic bill builders for tests. All values are invented or come from SPEC §13.3."""

from __future__ import annotations

from typing import Any

from schemas import ExtractedBill, PrintedTotals


def blank_totals() -> dict[str, Any]:
    """Every PrintedTotals key set to None."""
    return dict.fromkeys(PrintedTotals.model_fields)


def blank_data(provider: str = "IESCO", bill_month: str = "2026-09") -> dict[str, Any]:
    """A minimal valid payload: every key present, every optional value null."""
    return {
        "provider": provider,
        "tariff": None,
        "customer_type": None,
        "sanctioned_load_kw": None,
        "bill_month": bill_month,
        "reading_date": None,
        "issue_date": None,
        "due_date": None,
        "registers": [],
        "units_consumed": None,
        "charges": [],
        "total_charges": None,
        "taxes": [],
        "total_taxes": None,
        "current_bill": None,
        "arrears": None,
        "payable_within_due_date": None,
        "payable_after_due_date": None,
        "printed_totals": blank_totals(),
        "late_tiers": [],
        "fuel_adjustment": None,
        "history": [],
        "payment_history": [],
        "net_metering_evidence": [],
        "notes": [],
    }


def make_bill(provider: str = "IESCO", bill_month: str = "2026-09", **fields: Any) -> ExtractedBill:
    """Validate a blank payload with overrides; ``totals={...}`` sets printed_totals keys."""
    data = blank_data(provider, bill_month)
    totals = fields.pop("totals", {})
    data.update(fields)
    data["printed_totals"] = {**blank_totals(), **totals}
    return ExtractedBill.model_validate(data)


def reg(**fields: Any) -> dict[str, Any]:
    """A register payload."""
    base: dict[str, Any] = {
        "label": None, "previous": None, "current": None, "units": None, "multiplier": None
    }  # fmt: skip
    return base | fields


def charge(type_: str, amount: str, label: str = "Line", **fields: Any) -> dict[str, Any]:
    """A charge-line payload."""
    return {"type": type_, "label": label, "amount": amount, "units": None, "rate": None} | fields


def tax(type_: str, amount: str, label: str = "Tax") -> dict[str, Any]:
    """A tax-line payload."""
    return {"type": type_, "label": label, "amount": amount}


def hist(
    label: str, units: str | None = "10", bill: str | None = None, **fields: Any
) -> dict[str, Any]:
    """A history-row payload with a blank payment cell by default."""
    base: dict[str, Any] = {
        "label": label, "units": units, "bill": bill, "payment_cell": "blank", "payment": None,
        "status": None,
    }  # fmt: skip
    return base | fields


def tier(window: str, **fields: Any) -> dict[str, Any]:
    """A late-tier payload."""
    base: dict[str, Any] = {
        "window": window, "date_from": None, "date_to": None, "surcharge": None, "percent": None,
        "payable": None,
    }  # fmt: skip
    return base | fields


def fuel(**fields: Any) -> dict[str, Any]:
    """A fuel-adjustment payload."""
    return {"reference_month": None, "reference_units": None, "rate": None, "source": None} | fields
