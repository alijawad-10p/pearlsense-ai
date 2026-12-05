"""Reusable UI components (SPEC §15.2). Pure HTML builders plus a thin renderer.

Every dynamic value goes through ``html.escape``; the only unescaped text is this module's own
markup and the SPEC §15.6 wording. Builders return one line of HTML with no blank lines and no
leading indentation, so Markdown never turns it into a code block. ``app.py`` composes these and
Streamlit primitives and holds no style strings.

No identifier (bill ID, name, address, reference, account) is ever an argument of a builder that
displays it by default: callers pass only the labels and values a person should see.
"""

from __future__ import annotations

import calendar
import re
from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal, InvalidOperation
from html import escape
from typing import Any, Literal

import theme

BadgeKind = Literal["neutral", "success", "warning", "danger", "info"]
BannerKind = Literal["success", "warning", "error", "info"]
StepState = Literal["pending", "active", "done", "failed"]

STEPS: tuple[str, ...] = ("Decode", "Redact", "Review", "Extract", "Validate", "Answer")
NAV_DESTINATIONS: tuple[str, ...] = (
    "Dashboard",
    "Bill details",
    "Ask about this bill",
    "Batch results",
)

# SPEC §15.6, verbatim.
PRIVACY_NOTICE = (
    "Images are masked on this computer before anything is sent: local text recognition looks "
    "for likely personal details such as names, coordinates, phone numbers and identifiers, and "
    "you review and approve the masked preview before it is sent. Detection is best-effort and "
    "can miss things, so check the preview. Masked images and prompts are sent to the Google "
    "Gemini API free tier, where Google may use submitted content to improve its products and "
    "human reviewers may read it. This notice is for transparency; it does not replace your "
    "review. Don't upload bills containing personal information you are not willing to review."
)
DETECTION_LIMITATION = (
    "Personal details are detected automatically on this computer using text recognition and "
    "pattern rules. This reduces personal information in the image but does not guarantee its "
    "removal: handwriting, stamps, photos and unusual formats may be missed. Check the masked "
    "preview and add any missing area before you approve. If detection is unavailable, the "
    "image is blocked and never sent."
)
PRIVACY_COMPACT = "Images are masked on this computer before anything is sent."
MASKED_IMAGE_ALT = "Masked bill image sent to Gemini"

_BADGE_ICONS: dict[str, str] = {
    "neutral": "•",
    "success": "✓",
    "warning": "!",
    "danger": "✕",
    "info": "i",
}
_BANNER_ICONS: dict[str, str] = {"success": "✓", "warning": "!", "error": "✕", "info": "i"}
_STEP_WORDS: dict[str, str] = {
    "pending": "Pending",
    "active": "In progress",
    "done": "Done",
    "failed": "Failed",
}


class ComponentError(ValueError):
    """A component was given an argument outside its contract."""


# ------------------------------------------------------------------ formatting (SPEC §15.8)


def format_pkr(amount: Decimal | int | float | str | None) -> str:
    """``PKR 1,234.56``; ``Not shown on the bill`` when there is no amount."""
    if amount is None:
        return "Not shown on the bill"
    try:
        value = Decimal(str(amount))
    except InvalidOperation:
        raise ComponentError("not an amount") from None
    if not value.is_finite():
        raise ComponentError("not an amount")
    sign = "-" if value < 0 else ""
    return f"{sign}PKR {abs(value):,.2f}"


def format_month(value: date | str | None) -> str:
    """``September 2025`` from a date or a ``YYYY-MM`` / ``YYYY-MM-DD`` string."""
    if value is None:
        return "Not shown on the bill"
    if isinstance(value, date):
        year, month = value.year, value.month
    else:
        match = re.fullmatch(r"(\d{4})-(\d{2})(?:-\d{2})?", value)
        if not match:
            raise ComponentError("not a month")
        year, month = int(match.group(1)), int(match.group(2))
    if not 1 <= month <= 12:
        raise ComponentError("not a month")
    return f"{calendar.month_name[month]} {year}"


# ------------------------------------------------------------------ helpers


def _e(value: object) -> str:
    return escape(str(value), quote=True)


def _kind(kind: str, allowed: Sequence[str]) -> str:
    if kind not in allowed:
        raise ComponentError(f"unknown kind {kind!r}; expected one of {', '.join(allowed)}")
    return kind


def render(html: str) -> None:
    """Write one component to the page."""
    import streamlit as st

    st.markdown(html, unsafe_allow_html=True)


# ------------------------------------------------------------------ components


def badge(label: str, kind: BadgeKind = "neutral") -> str:
    """A status chip: colour paired with an icon and the text label."""
    _kind(kind, tuple(_BADGE_ICONS))
    return (
        f'<span class="ps-badge ps-badge-{kind}">'
        f'<span aria-hidden="true">{_BADGE_ICONS[kind]}</span><span>{_e(label)}</span></span>'
    )


def app_header(chips: Sequence[tuple[str, BadgeKind]] = ()) -> str:
    """The PearlSense AI name (text only, no logo) with status chips on the right."""
    chip_html = "".join(badge(label, kind) for label, kind in chips)
    return (
        '<header class="ps-header"><p class="ps-wordmark">PearlSense AI</p>'
        f'<div class="ps-chips" role="group" aria-label="Status">{chip_html}</div></header>'
    )


def page_title(title: str, purpose: str = "") -> str:
    lead = f'<p class="ps-purpose">{_e(purpose)}</p>' if purpose else ""
    return f'<h1 class="ps-title">{_e(title)}</h1>{lead}'


def section(title: str, subtitle: str = "") -> str:
    sub = f'<p class="ps-section-sub">{_e(subtitle)}</p>' if subtitle else ""
    return f'<div class="ps-section"><h2 class="ps-section-title">{_e(title)}</h2>{sub}</div>'


def kpi_card(label: str, value: str, hint: str = "", *, primary: bool = False) -> str:
    cls = "ps-card ps-kpi ps-kpi-primary" if primary else "ps-card ps-kpi"
    note = f'<p class="ps-kpi-hint">{_e(hint)}</p>' if hint else ""
    return (
        f'<div class="{cls}"><p class="ps-kpi-label">{_e(label)}</p>'
        f'<p class="ps-kpi-value">{_e(value)}</p>{note}</div>'
    )


def info_card(title: str, body: str) -> str:
    return (
        f'<div class="ps-card"><h3 class="ps-card-title">{_e(title)}</h3>'
        f'<p class="ps-card-body">{_e(body)}</p></div>'
    )


def banner(kind: BannerKind, title: str, body: str = "") -> str:
    """A message with an icon and text; errors and warnings are announced as alerts."""
    _kind(kind, tuple(_BANNER_ICONS))
    role = "alert" if kind in ("error", "warning") else "status"
    text = f'<p class="ps-banner-body">{_e(body)}</p>' if body else ""
    return (
        f'<div class="ps-banner ps-banner-{kind}" role="{role}">'
        f'<span class="ps-banner-icon" aria-hidden="true">{_BANNER_ICONS[kind]}</span>'
        f'<div><p class="ps-banner-title">{_e(title)}</p>{text}</div></div>'
    )


def stepper(states: Mapping[str, StepState] | None = None) -> str:
    """The six SPEC steps with a state each (default pending); the state is written as text."""
    states = states or {}
    unknown = [name for name in states if name not in STEPS]
    if unknown:
        raise ComponentError(f"unknown step {unknown[0]!r}")
    items = []
    for number, name in enumerate(STEPS, start=1):
        state = states.get(name, "pending")
        _kind(state, tuple(_STEP_WORDS))
        current = ' aria-current="step"' if state == "active" else ""
        items.append(
            f'<li class="ps-step ps-step-{state}"{current}>'
            f'<span class="ps-step-index">{number}</span><span>{_e(name)}</span>'
            f'<span class="ps-step-state">{_STEP_WORDS[state]}</span></li>'
        )
    return f'<ol class="ps-stepper" aria-label="Progress">{"".join(items)}</ol>'


def empty_state(title: str, body: str, action: str = "") -> str:
    act = f'<p class="ps-empty-action">{_e(action)}</p>' if action else ""
    return (
        f'<div class="ps-card ps-empty"><p class="ps-empty-title">{_e(title)}</p>'
        f'<p class="ps-empty-body">{_e(body)}</p>{act}</div>'
    )


def error_state(title: str, what: str, next_step: str, details: str = "") -> str:
    """Plain-language title, what happened, what to do next, collapsed technical details."""
    more = (
        '<details class="ps-details"><summary>Technical details</summary>'
        f"<p>{_e(details)}</p></details>"
        if details
        else ""
    )
    return (
        '<div class="ps-banner ps-banner-error" role="alert">'
        f'<span class="ps-banner-icon" aria-hidden="true">{_BANNER_ICONS["error"]}</span>'
        f'<div><p class="ps-banner-title">{_e(title)}</p>'
        f'<p class="ps-banner-body">{_e(what)}</p>'
        f'<p class="ps-banner-body"><strong>What to do next:</strong> {_e(next_step)}</p>'
        f"{more}</div></div>"
    )


def data_table(
    headers: Sequence[str],
    rows: Sequence[Sequence[object]],
    *,
    caption: str = "",
    right_aligned: Sequence[int] = (),
    emphasized_rows: Sequence[int] = (),
) -> str:
    """A table that scrolls inside its card; numeric columns are right-aligned, tabular."""
    right = set(right_aligned)
    bold = set(emphasized_rows)
    for row in rows:
        if len(row) != len(headers):
            raise ComponentError("a row has a different number of cells than the headers")

    def cell(tag: str, index: int, value: object, scope: str = "") -> str:
        cls = ' class="ps-right"' if index in right else ""
        return f"<{tag}{cls}{scope}>{_e(value)}</{tag}>"

    head = "".join(cell("th", i, h, ' scope="col"') for i, h in enumerate(headers))
    emphasis = ' class="ps-emphasis"'
    body = "".join(
        f"<tr{emphasis if n in bold else ''}>"
        + "".join(cell("td", i, v) for i, v in enumerate(row))
        + "</tr>"
        for n, row in enumerate(rows)
    )
    cap = f"<caption>{_e(caption)}</caption>" if caption else ""
    return (
        '<div class="ps-table-wrap" tabindex="0" role="region" '
        f'aria-label="{_e(caption or "Table")}">'
        f'<table class="ps-table">{cap}<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>'
        "</div>"
    )


def answer_card(
    question: str,
    answer: str,
    *,
    source: Literal["calculated", "model"] = "calculated",
    estimate: bool = False,
    alternatives: Sequence[str] = (),
) -> str:
    """A question and its answer as escaped text, with a source badge.

    Model-written answers are never HTML: ``answer`` and every alternative are escaped.
    """
    _kind(source, ("calculated", "model"))
    origin = (
        badge("Calculated from the bill", "info")
        if source == "calculated"
        else badge("Model-written", "neutral")
    )
    tags = origin + (badge("Estimate", "warning") if estimate else "")
    alts = "".join(
        f'<div class="ps-alt"><p class="ps-answer-a">{_e(a)}</p></div>' for a in alternatives
    )
    return (
        f'<div class="ps-card"><p class="ps-answer-q">{_e(question)}</p>'
        f'<p class="ps-answer-a">{_e(answer)}</p>{alts}'
        f'<div class="ps-answer-meta">{tags}</div></div>'
    )


def privacy_notice(*, compact: bool = False) -> str:
    """The SPEC §15.6 notice. Compact form: one line plus "Learn more" for the full text."""
    if compact:
        return (
            '<div class="ps-privacy"><p class="ps-privacy-title">Privacy</p>'
            f"<p>{_e(PRIVACY_COMPACT)}</p>"
            f'<details class="ps-details"><summary>Learn more</summary>'
            f"<p>{_e(PRIVACY_NOTICE)}</p></details></div>"
        )
    return (
        '<div class="ps-card ps-privacy"><p class="ps-privacy-title">Privacy</p>'
        f"<p>{_e(PRIVACY_NOTICE)}</p></div>"
    )


def consumption_chart(
    rows: Sequence[Mapping[str, Any]], *, palette: Mapping[str, str] | None = None
) -> Any:
    """Altair bars for the W12 history plus the current month, styled from the tokens.

    ``rows``: ``{"month": "2025-09", "units": 123, "current": bool}``. History bars use the
    brand navy, the current month the accent, gridlines the border colour. A token without a
    value raises ``theme.ThemeError``; pass ``palette`` only to override (tests).
    """
    import altair as alt

    def colour(name: str) -> str:
        return palette[name] if palette and name in palette else theme.require(name)

    navy, accent = colour("--ps-navy"), colour("--ps-accent")
    grid, text = colour("--ps-border"), colour("--ps-text-muted")
    data = {
        "values": [
            {
                "Month": format_month(str(r["month"])),
                "Units": r["units"],
                "Period": "Current month" if r.get("current") else "History",
            }
            for r in rows
        ]
    }
    chart = (
        alt.Chart(data)
        .mark_bar(cornerRadiusTopLeft=2, cornerRadiusTopRight=2)
        .encode(
            x=alt.X("Month:N", sort=None, axis=alt.Axis(labelAngle=-45, title=None)),
            y=alt.Y("Units:Q", axis=alt.Axis(title="Units", format=",d")),
            color=alt.Color(
                "Period:N",
                scale=alt.Scale(domain=["History", "Current month"], range=[navy, accent]),
                legend=alt.Legend(title=None, orient="top"),
            ),
            tooltip=[
                alt.Tooltip("Month:N"),
                alt.Tooltip("Units:Q", format=",d"),
                alt.Tooltip("Period:N"),
            ],
        )
        .configure_axis(gridColor=grid, domainColor=grid, labelColor=text, titleColor=text)
        .configure_view(strokeWidth=0)
        .properties(height=280)
    )
    return chart
