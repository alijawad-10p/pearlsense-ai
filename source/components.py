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
import string
from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal, InvalidOperation
from html import escape
from typing import Any, Literal

import theme

BadgeKind = Literal["neutral", "success", "warning", "danger", "info"]
BannerKind = Literal["success", "warning", "error", "info"]
StepState = Literal["pending", "active", "done", "failed"]
Tint = Literal["blue", "teal", "amber"]
TileTint = Literal["blue", "teal", "amber", "success", "warning", "danger"]
TINTS: tuple[str, ...] = ("blue", "teal", "amber")
TILE_TINTS: tuple[str, ...] = (*TINTS, "success", "warning", "danger")

STEPS: tuple[str, ...] = ("Decode", "Redact", "Review", "Extract", "Validate", "Answer")
#: What the page shows for a step; the internal stage names above are unchanged.
STEP_LABELS: dict[str, str] = {"Decode": "Upload"}
NAV_DESTINATIONS: tuple[str, ...] = (
    "Dashboard",
    "Bill details",
    "Ask about this bill",
    "Batch results",
)
PRIVACY_PAGE_TITLE = "Privacy & how it works"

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
PRIVACY_CARD_SUMMARY = (
    "Your bill is masked on this computer, and you approve the masked preview before anything "
    "is sent."
)
PRIVACY_CARD_BULLETS = (
    "Detection runs on this computer and can miss things such as handwriting, stamps or meter "
    "photos. Check the preview and draw over anything missed.",
    "Only the approved masked image is sent to the Gemini API free tier, where Google may use "
    "submitted content to improve its products and human reviewers may read it.",
    "If detection is unavailable, the image is blocked and never sent.",
)
PRIVACY_UPLOAD_WARNING = (
    "Don't upload bills containing personal information you are not willing to review."
)
PRIVACY_COMPACT = "Images are masked on this computer before anything is sent."
DETECTION_SHORT = "Detection is best-effort. Check the preview and mask anything it missed."
TEXT_ONLY_NOTICE = "Your question and the validated bill values are sent as text. No image is sent."
REVIEW_HINT = "Draw a box over anything personal that is still visible, then approve."
REVIEW_HINT_NONE = (
    "Look carefully for names, account or reference numbers, meter numbers and meter photos. "
    "Draw a box over each one, then approve."
)
SELECTION_PENDING = "Mask or clear the selected area first"
MASKED_IMAGE_ALT = "Masked bill image sent to Gemini"
PROVIDER_TINTS: dict[str, Tint] = {"KE": "blue", "LESCO": "teal", "IESCO": "amber"}

_BADGE_ICONS: dict[str, str] = {
    "neutral": "fiber_manual_record",
    "success": "check",
    "warning": "priority_high",
    "danger": "close",
    "info": "info",
}
_BANNER_ICONS: dict[str, str] = {
    "success": "check_circle", "warning": "error", "error": "cancel", "info": "info",
}  # fmt: skip
_QUEUE_ICONS: dict[str, str] = {
    "queued": "schedule", "running": "progress_activity", "ok": "check_circle",
    "review": "error", "failed": "cancel",
}  # fmt: skip
_QUEUE_WORDS: dict[str, str] = {
    "queued": "Queued",
    "running": "Reading now",
    "ok": "Read",
    "review": "Needs review",
    "failed": "Failed",
}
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
    # The page never shows a leading minus: a credit is written as one (the CSV keeps its sign).
    tail = " credit" if value < 0 else ""
    return f"PKR {abs(value):,.2f}{tail}"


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


def format_date(value: date | None) -> str:
    """``5 September 2025``; ``Not shown on the bill`` when there is no date."""
    if value is None:
        return "Not shown on the bill"
    return f"{value.day} {calendar.month_name[value.month]} {value.year}"


# ------------------------------------------------------------------ helpers


def _e(value: object) -> str:
    return escape(str(value), quote=True)


def _kind(kind: str, allowed: Sequence[str]) -> str:
    if kind not in allowed:
        raise ComponentError(f"unknown kind {kind!r}; expected one of {', '.join(allowed)}")
    return kind


def plain_markdown(text: str) -> str:
    """``text`` with every ASCII punctuation mark escaped, so Markdown shows it literally.

    For native Streamlit text (a progress label) that renders Markdown: a bill's label cannot
    then become emphasis, a link, a colour directive or maths.
    """
    return "".join("\\" + ch if ch in string.punctuation else ch for ch in text)


def render(html: str) -> None:
    """Write one component to the page."""
    import streamlit as st

    st.markdown(html, unsafe_allow_html=True)


def render_into(placeholder: Any, html: str) -> None:
    """Write one component into a Streamlit placeholder (``st.empty()``), replacing its content."""
    placeholder.markdown(html, unsafe_allow_html=True)


# ------------------------------------------------------------------ components


def ps_icon(name: str) -> str:
    """A Material Symbols icon by name (Streamlit ships the font); decorative, so hidden."""
    return f'<span class="ps-icon" aria-hidden="true">{_e(name)}</span>'


def badge(label: str, kind: BadgeKind = "neutral") -> str:
    """A status chip: colour paired with an icon and the text label."""
    _kind(kind, tuple(_BADGE_ICONS))
    return (
        f'<span class="ps-badge ps-badge-{kind}">'
        f"{ps_icon(_BADGE_ICONS[kind])}<span>{_e(label)}</span></span>"
    )


def sidebar_status(label: str, kind: BadgeKind = "success") -> str:
    """The sidebar footer status: a dot in the icon column, then its words."""
    _kind(kind, tuple(_BADGE_ICONS))
    return (
        f'<p class="ps-side-status ps-side-{kind}"><span class="ps-dot-col" aria-hidden="true">'
        f'<span class="ps-dot"></span></span>'
        f"{_e(label)}</p>"
    )


def chip(label: str, tint: Tint) -> str:
    """A provider or category chip in one of the three tints."""
    _kind(tint, TINTS)
    return f'<span class="ps-chip ps-chip-{tint}">{_e(label)}</span>'


def icon_tile(icon: str, tint: TileTint) -> str:
    """A tinted tile holding one Material icon by name (the text beside it says the same)."""
    _kind(tint, TILE_TINTS)
    return f'<span class="ps-tile ps-tile-{tint}" aria-hidden="true">{ps_icon(icon)}</span>'


def badge_row(badges: Sequence[tuple[str, BadgeKind]]) -> str:
    """Several status chips in one wrapping row."""
    return f'<div class="ps-chips">{"".join(badge(label, kind) for label, kind in badges)}</div>'


def page_title(
    title: str,
    purpose: str = "",
    pill: tuple[str, BadgeKind] | None = None,
    provider: str = "",
) -> str:
    """The page header: the title (and a provider chip) with one line on the left, one status pill
    on the right."""
    lead = f'<p class="ps-purpose">{_e(purpose)}</p>' if purpose else ""
    tag = ""
    if pill is not None:
        label, kind = pill
        tag = (
            f'<div class="ps-pill-slot" role="group" aria-label="Status">{badge(label, kind)}</div>'
        )
    who = str(provider_chip_cell(provider)) if provider else ""
    return (
        '<header class="ps-page-head"><div class="ps-page-row">'
        f'<div class="ps-title-group"><h1 class="ps-title">{_e(title)}</h1>{who}</div>{tag}</div>'
        f"{lead}</header>"
    )


def section(title: str, subtitle: str = "") -> str:
    sub = f'<p class="ps-section-sub">{_e(subtitle)}</p>' if subtitle else ""
    return f'<div class="ps-section"><h2 class="ps-section-title">{_e(title)}</h2>{sub}</div>'


def kpi_card(
    label: str, value: str, hint: str = "", icon: tuple[str, TileTint] | None = None
) -> str:
    note = f'<p class="ps-kpi-hint">{_e(hint)}</p>' if hint else ""
    tile = icon_tile(*icon) if icon else ""
    return (
        f'<div class="ps-card ps-kpi ps-lift">{tile}<p class="ps-kpi-label">{_e(label)}</p>'
        f'<p class="ps-kpi-value">{_e(value)}</p>{note}</div>'
    )


def card_grid(cards: Sequence[str]) -> str:
    """Cards in a responsive grid that wraps by width (no fixed column count)."""
    return f'<div class="ps-grid">{"".join(cards)}</div>'


def hero(
    eyebrow: str,
    title: str,
    body: str = "",
    chips: Sequence[tuple[str, Tint]] = (),
    accent: str = "",
    actions: bool = False,
) -> str:
    """The landing statement on amethyst: a label, one headline (one accent word), a line, chips."""
    mark = f' <span class="ps-hero-accent">{_e(accent)}</span>.' if accent else ""
    lead = f'<p class="ps-hero-body">{_e(body)}</p>' if body else ""
    row = f'<div class="ps-chips">{"".join(chip(*c) for c in chips)}</div>' if chips else ""
    return (
        '<section class="ps-hero"><div class="ps-hero-main">'
        f'<p class="ps-eyebrow">{_e(eyebrow)}</p>'
        f'<h2 class="ps-hero-title">{_e(title)}{mark}</h2>{lead}{row}</div>'
        f"{hero_actions() if actions else ''}</section>"
    )


def hero_actions() -> str:
    """The two hero actions as in-page links (no script): the upload target and the samples."""
    return (
        '<div class="ps-hero-actions">'
        '<a class="ps-btn ps-btn-primary" href="#ps-upload">Upload a bill</a>'
        '<a class="ps-btn ps-btn-outline" href="#ps-samples">Try a sample bill</a></div>'
    )


def anchor(name: str) -> str:
    """An empty target for an in-page link."""
    return f'<span id="{_e(name)}" class="ps-anchor"></span>'


def steps_strip(steps: Sequence[tuple[str, str]]) -> str:
    """A short numbered "how it works" strip: ``(title, one line)`` per step."""
    items = "".join(
        f'<li class="ps-how-item"><span class="ps-how-n" aria-hidden="true">{n}</span>'
        f'<div><p class="ps-how-title">{_e(title)}</p><p class="ps-how-body">{_e(body)}</p></div>'
        "</li>"
        for n, (title, body) in enumerate(steps, start=1)
    )
    return f'<ol class="ps-how" aria-label="How it works">{items}</ol>'


def summary_hero(
    label: str,
    amount: str,
    meta: str,
    facts: Sequence[tuple[str, str]] = (),
    badges: Sequence[tuple[str, BadgeKind]] = (),
) -> str:
    """The bill's headline: the amount to pay, a context line, key facts and status chips."""
    fact_html = "".join(
        f"<div><dt>{_e(name)}</dt><dd>{_e(value)}</dd></div>" for name, value in facts
    )
    chips = badge_row(badges) if badges else ""
    return (
        f'<section class="ps-hero ps-summary"><p class="ps-eyebrow">{_e(label)}</p>'
        f'<p class="ps-amount">{_e(amount)}</p><p class="ps-hero-body">{_e(meta)}</p>'
        f'<dl class="ps-facts">{fact_html}</dl>{chips}</section>'
    )


def info_card(title: str, body: str) -> str:
    return (
        f'<div class="ps-card ps-lift"><h3 class="ps-card-title">{_e(title)}</h3>'
        f'<p class="ps-card-body">{_e(body)}</p></div>'
    )


def banner(kind: BannerKind, title: str, body: str = "") -> str:
    """A message with an icon and text; errors and warnings are announced as alerts."""
    _kind(kind, tuple(_BANNER_ICONS))
    role = "alert" if kind in ("error", "warning") else "status"
    text = f'<p class="ps-banner-body">{_e(body)}</p>' if body else ""
    return (
        f'<div class="ps-banner ps-banner-{kind}" role="{role}">'
        f'<span class="ps-banner-icon" aria-hidden="true">{ps_icon(_BANNER_ICONS[kind])}</span>'
        f'<div><p class="ps-banner-title">{_e(title)}</p>{text}</div></div>'
    )


def stepper(
    states: Mapping[str, StepState] | None = None, details: Mapping[str, str] | None = None
) -> str:
    """The six SPEC steps as a six-column progress row, the state written as text.

    ``details`` replaces the status word of a step (Redact: "2 masked"). Below 768px the row is
    replaced by one line, "Step 3 of 6 · Review", with a thin progress bar.
    """
    states = states or {}
    details = details or {}
    unknown = [name for name in (*states, *details) if name not in STEPS]
    if unknown:
        raise ComponentError(f"unknown step {unknown[0]!r}")
    items = []
    previous = "pending"
    for number, name in enumerate(STEPS, start=1):
        state = states.get(name, "pending")
        _kind(state, tuple(_STEP_WORDS))
        current = ' aria-current="step"' if state == "active" else ""
        joined = " ps-step-joined" if state == "done" and previous == "done" else ""
        word = details.get(name) or (
            "Your turn"
            if state == "active" and name == "Review"
            else "Stopped"
            if state == "failed"
            else _STEP_WORDS[state]
        )
        mark = (
            ps_icon("check")
            if state == "done"
            else ps_icon("close")
            if state == "failed"
            else number
        )
        items.append(
            f'<li class="ps-step ps-step-{state}{joined}"{current}>'
            f'<span class="ps-step-index">{mark}</span>'
            f'<span class="ps-step-label">{_e(STEP_LABELS.get(name, name))}</span>'
            f'<span class="ps-step-state">{_e(word)}</span></li>'
        )
        previous = state
    done = sum(1 for name in STEPS if states.get(name) == "done")
    here = next((n for n, name in enumerate(STEPS, 1) if states.get(name) != "done"), len(STEPS))
    stopped = " · Stopped" if states.get(STEPS[here - 1]) == "failed" else ""
    compact = (
        f'<div class="ps-stepper-compact"><p class="ps-stepper-line">Step {here} of {len(STEPS)}'
        f" · {_e(STEP_LABELS.get(STEPS[here - 1], STEPS[here - 1]))}"
        f"{stopped}</p>"
        f'<progress class="ps-stepbar" max="{len(STEPS)}" value="{done}" '
        f'aria-label="Steps done">{done} of {len(STEPS)}</progress></div>'
    )
    return f'<ol class="ps-stepper" aria-label="Progress">{"".join(items)}</ol>{compact}'


def empty_state(
    title: str, body: str, icon: str = "help", tint: Tint = "blue", *, card: bool = True
) -> str:
    """Icon tile, title and one line. With ``card=False`` only the inner column is returned, for
    a bordered Streamlit container that also holds the action buttons."""
    inner = (
        f'<div class="ps-empty-inner">{icon_tile(icon, tint)}'
        f'<p class="ps-empty-title">{_e(title)}</p><p class="ps-empty-body">{_e(body)}</p></div>'
    )
    return f'<div class="ps-card ps-empty">{inner}</div>' if card else inner


PREVIEW_CARDS: tuple[tuple[str, str, str, Tint], ...] = (
    ("Payable", "Amount due before and after the due date", "payments", "blue"),
    ("Units", "Units consumed this month", "bolt", "teal"),
    ("Due date", "When to pay to avoid the late amount", "calendar_month", "amber"),
    ("Checks", "Arithmetic checks on the printed figures", "task_alt", "teal"),
)


def preview_cards() -> str:
    """ "What you'll get": four static cards, each a tinted icon tile, a label and one line."""
    cards = "".join(
        f'<div class="ps-card ps-preview">{icon_tile(icon, tint)}'
        f'<p class="ps-kpi-label">{_e(label)}</p><p class="ps-preview-line">{_e(line)}</p></div>'
        for label, line, icon, tint in PREVIEW_CARDS
    )
    return f'<div class="ps-grid ps-grid-4">{cards}</div>'


def caption(text: str) -> str:
    """One short line of helper text."""
    return f'<p class="ps-caption">{_e(text)}</p>'


def sample_card(provider: str, label: str) -> str:
    """A sample-bill card: a document tile (no image), the name and chip, one caption line."""
    tint = PROVIDER_TINTS.get(provider, "blue")
    return (
        f'<div class="ps-sample-preview" aria-hidden="true">{ps_icon("description")}</div>'
        f'<div class="ps-sample"><p class="ps-sample-name">{_e(label)}</p>'
        f"{chip(provider, tint)}</div>"
        '<p class="ps-sample-note">Training set · masked preview first</p>'
    )


def process_strip(steps: Sequence[str]) -> str:
    """The finished-run strip: "Bill decoded" and each step with a check mark."""
    done = "".join(
        '<li class="ps-strip-step"><span class="ps-check-badge" aria-hidden="true">'
        f"{ps_icon('check')}</span>"
        f"{_e(name)}</li>"
        for name in steps
    )
    return (
        '<section class="ps-card ps-process" aria-label="Processing status">'
        '<p class="ps-process-title">Bill decoded</p>'
        f'<ul class="ps-strip-steps">{done}</ul></section>'
    )


def process_steps(states: Mapping[str, StepState]) -> str:
    """The steps of a run (inside ``st.status``): each is green once done."""
    items = []
    for name, state in states.items():
        _kind(state, tuple(_STEP_WORDS))
        mark = ps_icon(
            {
                "pending": "schedule",
                "active": "progress_activity",
                "done": "check",
                "failed": "close",
            }[state]
        )
        current = ' aria-current="step"' if state == "active" else ""
        items.append(
            f'<li class="ps-run-item ps-run-{state}"{current}>'
            f'<span class="ps-run-icon" aria-hidden="true">{mark}</span><span>{_e(name)}</span>'
            f'<span class="ps-run-state">{_STEP_WORDS[state]}</span></li>'
        )
    return f'<ul class="ps-run" aria-label="Steps">{"".join(items)}</ul>'


def error_state(title: str, what: str, *, blocked: bool = False) -> str:
    """A title and one sentence. Only the icon and the title are red; the body is body text.

    ``blocked`` marks a gate that cannot be passed (not a failure to retry) with its own icon.
    """
    icon = ps_icon("block" if blocked else _BANNER_ICONS["error"])
    kind = "ps-banner ps-banner-error ps-banner-blocked" if blocked else "ps-banner ps-banner-error"
    return (
        f'<div class="{kind}" role="alert">'
        f'<span class="ps-banner-icon" aria-hidden="true">{icon}</span>'
        f'<div><p class="ps-banner-title">{_e(title)}</p>'
        f'<p class="ps-banner-body">{_e(what)}</p></div></div>'
    )


def table_note(text: str) -> str:
    """One muted line above a table."""
    return f'<p class="ps-table-note">{_e(text)}</p>'


class Html(str):
    """Markup built by this module (already escaped); a table cell shows it as it is."""


def flags_cell(checks: Sequence[tuple[str, str]], count: int = 0) -> Html:
    """The Flags cell: a muted dash for none; one flag as "C7 · name"; several as "N flags"
    with the check IDs in the tooltip. Always one line."""
    count = max(count, len(checks))
    if not count:
        return Html('<span class="ps-muted" aria-label="No flags">\u2013</span>')
    if len(checks) == 1:
        cid, name = checks[0]
        return Html(badge(f"{cid} \u00b7 {name}", "warning"))
    if count == 1:
        return Html(badge("1 flag", "warning"))
    ids = ", ".join(cid for cid, _name in checks)
    title = f' title="{_e(ids)}"' if ids else ""
    return Html(f"<span{title}>{badge(f'{count} flags', 'warning')}</span>")


def status_badge_cell(label: str, kind: BadgeKind) -> Html:
    """A status badge as a table cell."""
    return Html(badge(label, kind))


def provider_chip_cell(provider: str) -> Html:
    """The provider as a tinted chip (plain text for a bill whose provider was not read)."""
    tint = PROVIDER_TINTS.get(provider)
    return Html(chip(provider, tint) if tint else _e(provider))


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
        shown = str(value) if isinstance(value, Html) else _e(value)
        return f"<{tag}{cls}{scope}>{shown}</{tag}>"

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


def message_text(text: str) -> str:
    """A person's own words as escaped text (a chat message)."""
    return f'<p class="ps-answer-a">{_e(text)}</p>'


def answer_text(
    answer: str, *, source: Literal["calculated", "model"] = "calculated", estimate: bool = False
) -> str:
    """An answer as escaped text with its source badge, for a chat message.

    Model-written answers are never HTML: ``answer`` is escaped.
    """
    _kind(source, ("calculated", "model"))
    origin = (
        badge("Calculated from the bill", "info")
        if source == "calculated"
        else badge("Model-written", "neutral")
    )
    tags = origin + (badge("Estimate", "warning") if estimate else "")
    return (
        f'<div class="ps-answer"><p class="ps-answer-a">{_e(answer)}</p>'
        f'<div class="ps-answer-meta">{tags}</div></div>'
    )


def size_label(width: int, height: int) -> str:
    return f"{width} × {height} px"  # noqa: RUF001


def region_row(number: int, reason: str, size: str) -> str:
    """One masked area: number, reason and size label (the Remove button sits beside it)."""
    return (
        f'<div class="ps-region"><span class="ps-region-n">{number}</span>'
        f'<div><p class="ps-region-reason">{_e(reason)}</p>'
        f'<p class="ps-region-box">{_e(size)}</p></div></div>'
    )


def hint(text: str) -> str:
    """One quiet line of helper text."""
    return f'<p class="ps-hint">{_e(text)}</p>'


def callout_line(text: str) -> str:
    """A short emphasised line, for example the size of the selected area."""
    return f'<p class="ps-callout-line">{_e(text)}</p>'


CheckItem = tuple[str, str, bool] | tuple[str, str, bool, str]


def checklist(
    items: Sequence[CheckItem], *, fail_label: str = "Fail", fail_kind: BadgeKind = "danger"
) -> str:
    """A pass/fail list: ``(label, detail, passed[, tooltip])``; the result is written as text too.

    The optional tooltip carries the raw text behind a plain-language row.
    """
    rows = []
    cls, icon = ("warn", "warning") if fail_kind == "warning" else ("fail", "close")
    for item in items:
        label, detail, ok = item[0], item[1], item[2]
        tip = f' title="{_e(item[3])}"' if len(item) == 4 and item[3] else ""
        state = badge("Pass", "success") if ok else badge(fail_label, fail_kind)
        rows.append(
            f'<li class="ps-check ps-check-{"ok" if ok else cls}"{tip}>'
            '<span class="ps-check-icon" aria-hidden="true">'
            f"{ps_icon('check' if ok else icon)}</span>"
            f'<div><p class="ps-check-label">{_e(label)}</p>'
            f'<p class="ps-check-detail">{_e(detail)}</p></div>'
            f'<span class="ps-check-state">{state}</span></li>'
        )
    return f'<ul class="ps-checklist" aria-label="Verification">{"".join(rows)}</ul>'


def tip(text: str, raw: str) -> Html:
    """``text`` as a table cell whose tooltip is ``raw``."""
    return Html(f'<span title="{_e(raw)}">{_e(text)}</span>')


def queue(items: Sequence[tuple[str, str, str]]) -> str:
    """Bills in a batch: ``(name, detail, state)``, state queued/running/ok/review/failed."""
    rows = []
    for name, detail, state in items:
        _kind(state, tuple(_QUEUE_WORDS))
        current = ' aria-current="step"' if state == "running" else ""
        rows.append(
            f'<li class="ps-queue-item ps-queue-{state}"{current}>'
            f'<span class="ps-queue-icon" aria-hidden="true">{ps_icon(_QUEUE_ICONS[state])}</span>'
            f'<span class="ps-queue-name">{_e(name)}</span>'
            f'<span class="ps-queue-detail">{_e(detail)}</span>'
            f'<span class="ps-queue-state">{_QUEUE_WORDS[state]}</span></li>'
        )
    return f'<ul class="ps-queue" aria-label="Bills">{"".join(rows)}</ul>'


def privacy_notice() -> str:
    """The SPEC §15.6 notice, in full."""
    return (
        '<div class="ps-card ps-privacy"><p class="ps-privacy-title">Privacy</p>'
        f"<p>{_e(PRIVACY_NOTICE)}</p></div>"
    )


def limits_list() -> str:
    """The privacy page's "Limits": the approved bullets and the upload warning, no card."""
    items = (*PRIVACY_CARD_BULLETS, PRIVACY_UPLOAD_WARNING)
    return '<ul class="ps-limits">' + "".join(f"<li>{_e(b)}</li>" for b in items) + "</ul>"


def privacy_strip() -> str:
    """One calm line, the same words as the privacy card summary."""
    return (
        '<div class="ps-card ps-strip"><p class="ps-strip-line">'
        f"<strong>Private by design.</strong> {_e(PRIVACY_CARD_SUMMARY)}</p></div>"
    )


def privacy_card() -> str:
    """The dashboard privacy card's content: a shield tile, the same statement and its expander.

    The caller puts it in a bordered container, with the "How masking works" link as the last line.
    """
    return (
        '<div class="ps-privacy-card"><div class="ps-privacy-head">'
        f"{icon_tile('verified_user', 'teal')}"
        '<p class="ps-privacy-title">Privacy</p></div>'
        '<p class="ps-strip-line"><strong>Private by design.</strong> '
        f"{_e(PRIVACY_CARD_SUMMARY)}</p>"
        '<details class="ps-details"><summary>Privacy and detection limits</summary><ul>'
        + "".join(f"<li>{_e(b)}</li>" for b in PRIVACY_CARD_BULLETS)
        + "</ul></details></div>"
    )


CANVAS_MAX_PX = 1100  # the preview is downscaled to this width for the chart only
SELECTION_NAME = "brush"


def _data_uri(image: Any) -> str:
    """A PNG data URI of ``image`` (a masked preview, never the original), at most 1100px wide."""
    import base64
    import io

    shown = image.convert("RGB")
    if shown.width > CANVAS_MAX_PX:
        shown = shown.resize((CANVAS_MAX_PX, round(shown.height * CANVAS_MAX_PX / shown.width)))
    buffer = io.BytesIO()
    shown.save(buffer, "PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def mask_canvas(
    image: Any, size: tuple[int, int], boxes: Sequence[tuple[int, int, int, int]] = ()
) -> Any:
    """The masked preview as an Altair chart whose x and y scales are image pixels (y reversed).

    A rectangular brush (``SELECTION_NAME``) lets the person drag over anything personal; the
    selection comes back in image pixels. Each existing mask gets an outline labelled
    "Masked area N" so a list row can highlight it. The brush is outlined in ``--ps-danger``.
    """
    import altair as alt

    width, height = size
    x_scale = alt.Scale(domain=[0, width], nice=False, zero=False)
    y_scale = alt.Scale(domain=[height, 0], nice=False, zero=False)

    def x(field: str = "x") -> Any:
        return alt.X(f"{field}:Q", scale=x_scale, axis=None)

    def y(field: str = "y") -> Any:
        return alt.Y(f"{field}:Q", scale=y_scale, axis=None)

    danger, surface = theme.require("--ps-danger"), theme.require("--ps-surface")
    brush = alt.selection_interval(
        name=SELECTION_NAME,
        encodings=["x", "y"],
        mark=alt.BrushConfig(stroke=danger, strokeWidth=3, fill=danger, fillOpacity=0.12),
    )
    picture = (
        alt.Chart(
            {"values": [{"x": 0, "y": 0, "x2": width, "y2": height, "url": _data_uri(image)}]}
        )
        .mark_image(aspect=False)
        .encode(x=x(), y=y(), x2="x2:Q", y2="y2:Q", url="url:N")
    )
    corners = alt.Chart({"values": [{"x": 0, "y": 0}, {"x": width, "y": height}]})
    layers = [
        picture,
        corners.mark_point(opacity=0).encode(x=x(), y=y()).add_params(brush),
    ]
    if boxes:
        outlines = alt.Chart(
            {
                "values": [
                    {"x": a, "y": b, "x2": c, "y2": d, "name": f"Masked area {n}"}
                    for n, (a, b, c, d) in enumerate(boxes, start=1)
                ]
            }
        )
        layers.insert(
            1,
            outlines.mark_rect(fillOpacity=0, stroke=surface, strokeWidth=1).encode(
                x=x(), y=y(), x2="x2:Q", y2="y2:Q", description="name:N"
            ),
        )
    return (
        alt.layer(*layers)
        .properties(
            width="container",
            height="container",
            padding=0,
            autosize=alt.AutoSizeParams(type="fit", contains="padding"),
        )
        .configure_view(strokeWidth=0)
    )


def consumption_chart(
    rows: Sequence[Mapping[str, Any]], *, palette: Mapping[str, str] | None = None
) -> Any:
    """Altair bars for the W12 history plus the current month, styled from the tokens.

    ``rows``: ``{"month": "2025-09", "units": 123, "current": bool, "amount": "PKR 1.00"}``
    (``amount`` is optional text). History bars use ``--ps-chart-bar``, the current month
    ``--ps-primary``, gridlines the hairline border. Hovering a bar highlights it and shows month,
    units and amount. A token without a value raises ``theme.ThemeError``; pass ``palette`` only
    to override (tests).
    """
    import altair as alt

    def colour(name: str) -> str:
        return palette[name] if palette and name in palette else theme.require(name)

    history, current = colour("--ps-chart-bar"), colour("--ps-primary")
    grid, text = colour("--ps-border"), colour("--ps-text-body")
    surface = colour("--ps-surface")
    data = {
        "values": [
            {
                "Month": format_month(str(r["month"])),
                "Units": r["units"],
                "Period": "Current month" if r.get("current") else "History",
                "Amount": str(r.get("amount") or "Not shown on the bill"),
            }
            for r in rows
        ]
    }
    hover = alt.selection_point(on="mouseover", clear="mouseout", fields=["Month"], name="hover")
    chart = (
        alt.Chart(data)
        .mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
        .encode(
            x=alt.X("Month:N", sort=None, axis=alt.Axis(labelAngle=-45, title=None)),
            y=alt.Y("Units:Q", axis=alt.Axis(title="Units", format=",d")),
            color=alt.Color(
                "Period:N",
                scale=alt.Scale(domain=["History", "Current month"], range=[history, current]),
                legend=alt.Legend(title=None, orient="top"),
            ),
            opacity=alt.condition(hover, alt.value(1.0), alt.value(0.75)),
            tooltip=[
                alt.Tooltip("Month:N"),
                alt.Tooltip("Units:Q", format=",d"),
                alt.Tooltip("Amount:N"),
            ],
        )
        .add_params(hover)
        .configure_axis(gridColor=grid, domainColor=grid, labelColor=text, titleColor=text)
        .configure_view(strokeWidth=0, fill=surface)
        .properties(height=280)
    )
    return chart
