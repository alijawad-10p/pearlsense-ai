"""Design tokens and stylesheet loading for the UI (SPEC §15.1, §15.2).

The token *names* and the scale come from the SPEC; the colour values are the owner-approved
PearlSense palette (Ali, 2026-12-05), recorded in ``eval/ui/brand-reference.md``. A token with
``value=None`` is an optional one the palette does not define: it is never written to the page,
and nothing here substitutes a guessed colour.

``inject()`` emits ``assets/styles.css`` once per script run. The page text uses a system sans-serif
stack; no web font is requested.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from config import SOURCE_DIR, PearlSenseError

STYLESHEET = SOURCE_DIR / "assets" / "styles.css"

Role = Literal["brand", "neutral", "semantic", "focus", "scale"]


class ThemeError(PearlSenseError):
    """A design token is needed but has no value."""


@dataclass(frozen=True)
class Token:
    name: str
    role: Role
    value: str | None
    note: str


# Colour values: the owner-approved design handoff (Ali, 2026-12-06), 10Pearls Design System
# (Indigo), Product UI layer. ``eval/ui/design-handoff/tokens.css`` is the source and the names
# below are its names. ``None`` is an optional token the design does not define.
COLOR_VALUES: dict[str, str | None] = {
    "--ps-amethyst": "#201b4e",
    "--ps-amethyst-active": "#2b2c88",
    "--ps-amethyst-hover": "rgba(255, 255, 255, 0.06)",  # hover on amethyst (09e)
    "--ps-on-amethyst": "#fdfcfd",
    "--ps-on-amethyst-muted": "#b5b2bc",
    "--ps-on-amethyst-accent": "#99a5f9",
    "--ps-primary": "#4f50d8",
    "--ps-primary-hover": "#3d3eb0",
    "--ps-primary-soft": "#eef0fe",
    "--ps-primary-border-hover": "#6366f1",  # hover border only, never text
    "--ps-focus": "#dde1fd",
    "--ps-chart-bar": "#bbc3fb",
    "--ps-chart-bar-hover": "#7787f5",
    "--ps-canvas": "#eeedef",
    "--ps-surface": "#fdfcfd",
    "--ps-surface-subtle": "#f9f8f9",
    "--ps-border": "#dcdbdd",
    "--ps-border-subtle": "#e4e2e4",
    "--ps-border-strong": "#c8c7cb",
    "--ps-text": "#211f26",
    "--ps-text-body": "#47454e",
    "--ps-text-muted": "#6f6d78",  # on cards only: 4.96:1 on a card, 4.35:1 on the canvas
    "--ps-success": "#166e65",
    "--ps-success-bg": "#e8f7f5",
    "--ps-success-dot": "#2aa69a",  # a dot, never text
    "--ps-warning": "#7a4e09",
    "--ps-warning-bg": "#fef7ec",
    "--ps-danger": "#c42828",
    "--ps-danger-bg": "#ffeeee",
    "--ps-chip-ke": "#3d3eb0",
    "--ps-chip-ke-bg": "#eef0fe",
    "--ps-chip-lesco": "#166e65",
    "--ps-chip-lesco-bg": "#e8f7f5",
    "--ps-chip-iesco": "#7a4e09",
    "--ps-chip-iesco-bg": "#fef7ec",
}

_COLOR_NOTES: dict[str, str] = {
    "--ps-amethyst": "sidebar and hero surface",
    "--ps-amethyst-active": "active navigation item",
    "--ps-amethyst-hover": "hover on an inactive navigation item",
    "--ps-on-amethyst": "text on amethyst",
    "--ps-on-amethyst-muted": "muted text and icons on amethyst",
    "--ps-on-amethyst-accent": "active navigation icon, hero highlight word",
    "--ps-primary": "buttons, active tab underline, current-month bar",
    "--ps-primary-hover": "hover, chip text on primary-soft",
    "--ps-primary-soft": "icon tiles, KE chip, secondary hover, drop zone hover",
    "--ps-primary-border-hover": "drop zone and chip hover border, never text",
    "--ps-focus": "3px focus ring",
    "--ps-chart-bar": "chart history bars",
    "--ps-chart-bar-hover": "chart bar hover",
    "--ps-canvas": "page background",
    "--ps-surface": "cards and inputs",
    "--ps-surface-subtle": "skeletons and code chips",
    "--ps-border": "card and input borders",
    "--ps-border-subtle": "row dividers",
    "--ps-border-strong": "dashed drop zone, input outline",
    "--ps-text": "headings and values",
    "--ps-text-body": "body text and all secondary text on the canvas",
    "--ps-text-muted": "meta text on cards only",
    "--ps-success": "success text",
    "--ps-success-bg": "success background",
    "--ps-success-dot": "status dot only",
    "--ps-warning": "warning text",
    "--ps-warning-bg": "warning background",
    "--ps-danger": "error text",
    "--ps-danger-bg": "error background",
    "--ps-chip-ke": "KE chip text",
    "--ps-chip-ke-bg": "KE chip background",
    "--ps-chip-lesco": "LESCO chip text",
    "--ps-chip-lesco-bg": "LESCO chip background",
    "--ps-chip-iesco": "IESCO chip text",
    "--ps-chip-iesco-bg": "IESCO chip background",
}

_ROLE_OF: dict[str, Role] = {
    "--ps-focus": "focus",
    **{
        n: "semantic"
        for n in COLOR_VALUES
        if n.startswith(("--ps-success", "--ps-warn", "--ps-dang"))
    },
    **{
        n: "neutral"
        for n in COLOR_VALUES
        if n.startswith(("--ps-canvas", "--ps-surface", "--ps-border", "--ps-text"))
    },
}

# Colour tokens the design leaves undefined on purpose: leaving one unset is not a gap.
OPTIONAL_TOKENS: frozenset[str] = frozenset()

_SYSTEM_SANS = '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif'
_SYSTEM_MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

SCALE_VALUES: dict[str, str] = {
    "--ps-font": _SYSTEM_SANS,
    "--ps-font-mono": _SYSTEM_MONO,
    "--ps-fs-hero": "40px",
    "--ps-fs-page": "26px",
    "--ps-fs-section": "18px",
    "--ps-fs-body": "15px",
    "--ps-fs-ui": "14px",
    "--ps-fs-meta": "13px",
    "--ps-fs-eyebrow": "12px",
    "--ps-size-12": "12px",
    "--ps-size-14": "14px",
    "--ps-size-16": "16px",
    "--ps-size-20": "20px",
    "--ps-size-24": "24px",
    "--ps-size-32": "32px",
    "--ps-leading-body": "1.5",
    "--ps-leading-heading": "1.25",
    "--ps-space-1": "4px",
    "--ps-space-2": "8px",
    "--ps-space-3": "12px",
    "--ps-space-4": "16px",
    "--ps-space-5": "20px",
    "--ps-space-6": "24px",
    "--ps-space-8": "32px",
    "--ps-space-10": "40px",
    "--ps-radius-chip": "6px",
    "--ps-radius-control": "8px",
    "--ps-radius-card": "12px",
    "--ps-radius-pill": "999px",
    "--ps-border-width": "1px",
    "--ps-shadow-hover": "0 8px 24px rgba(33, 31, 38, 0.12), 0 2px 6px rgba(33, 31, 38, 0.08)",
    "--ps-ease": "cubic-bezier(0.22, 0.61, 0.36, 1)",
    "--ps-duration": "160ms",
    "--ps-target": "44px",
    "--ps-content-max": "1200px",
    "--ps-focus-ring": "3px",
    "--ps-header-height": "3.75rem",
}

TOKENS: dict[str, Token] = {
    **{
        name: Token(name, _ROLE_OF.get(name, "brand"), COLOR_VALUES[name], _COLOR_NOTES[name])
        for name in COLOR_VALUES
    },
    **{name: Token(name, "scale", value, "design handoff") for name, value in SCALE_VALUES.items()},
}

# Pairs checked for contrast (SPEC §15.7): (foreground, background, minimum ratio, what it is).
# Every pair here must pass (tests/test_theme.py). Text 4.5:1; icons and focus lines 3:1.
CONTRAST_PAIRS: tuple[tuple[str, str, float, str], ...] = (
    ("--ps-text", "--ps-canvas", 4.5, "heading text on the canvas"),
    ("--ps-text-body", "--ps-canvas", 4.5, "body text on the canvas"),
    ("--ps-text", "--ps-surface", 4.5, "heading text on a card"),
    ("--ps-text-body", "--ps-surface", 4.5, "body text on a card"),
    ("--ps-text-muted", "--ps-surface", 4.5, "meta text on a card"),
    ("--ps-on-amethyst", "--ps-amethyst", 4.5, "text on amethyst"),
    ("--ps-on-amethyst-muted", "--ps-amethyst", 4.5, "muted text on amethyst"),
    ("--ps-on-amethyst-accent", "--ps-amethyst", 4.5, "accent icon and word on amethyst"),
    ("--ps-on-amethyst", "--ps-amethyst-active", 4.5, "text on the active navigation item"),
    ("--ps-on-amethyst-accent", "--ps-amethyst-active", 3.0, "active icon on the active item"),
    ("--ps-on-amethyst", "--ps-primary", 4.5, "white text on a primary button"),
    ("--ps-on-amethyst", "--ps-primary-hover", 4.5, "white text on a hovered primary button"),
    ("--ps-primary", "--ps-surface", 4.5, "primary text on a card (secondary button)"),
    ("--ps-primary", "--ps-primary-soft", 4.5, "primary text on its soft tint"),
    ("--ps-success", "--ps-success-bg", 4.5, "success text on its background"),
    ("--ps-warning", "--ps-warning-bg", 4.5, "warning text on its background"),
    ("--ps-danger", "--ps-danger-bg", 4.5, "error text on its background"),
    ("--ps-chip-ke", "--ps-chip-ke-bg", 4.5, "KE chip text"),
    ("--ps-chip-lesco", "--ps-chip-lesco-bg", 4.5, "LESCO chip text"),
    ("--ps-chip-iesco", "--ps-chip-iesco-bg", 4.5, "IESCO chip text"),
    ("--ps-primary", "--ps-surface", 3.0, "focus line and current-month bar on a card"),
    ("--ps-primary", "--ps-canvas", 3.0, "focus line on the canvas"),
    ("--ps-on-amethyst", "--ps-amethyst", 3.0, "focus line on amethyst"),
)

# Pairs the approved design does NOT bring to the usual minimum. They are reported, not hidden,
# and a test pins their ratios (README "Contrast rules": these are the stated exceptions).
BELOW_MINIMUM_PAIRS: tuple[tuple[str, str, float, str], ...] = (
    ("--ps-text-muted", "--ps-canvas", 4.5, "meta text on the canvas (use the body colour)"),
    ("--ps-on-amethyst", "--ps-primary-border-hover", 4.5, "white text on #6366f1 (never used)"),
    ("--ps-success-dot", "--ps-surface", 3.0, "status dot on a card (a dot, never text)"),
    ("--ps-border", "--ps-surface", 3.0, "card border (decorative hairline)"),
    ("--ps-border-strong", "--ps-surface", 3.0, "input and drop zone outline"),
    ("--ps-focus", "--ps-surface", 3.0, "focus halo alone on a card"),
    ("--ps-chart-bar", "--ps-surface", 3.0, "chart history bar on a card"),
)


def value_of(name: str, tokens: Mapping[str, Token] = TOKENS) -> str | None:
    token = tokens.get(name)
    return token.value if token else None


def require(name: str, tokens: Mapping[str, Token] = TOKENS) -> str:
    """The token's value, or ``ThemeError`` (never a guessed colour)."""
    value = value_of(name, tokens)
    if value is None:
        raise ThemeError(f"{name} has no value yet (UNVERIFIED); it must come from SPEC or Ali")
    return value


def unresolved(tokens: Mapping[str, Token] = TOKENS) -> list[str]:
    """Required tokens without a value, in registry order."""
    return [t.name for t in tokens.values() if t.value is None and t.name not in OPTIONAL_TOKENS]


def css_variables(tokens: Mapping[str, Token] = TOKENS) -> str:
    """A ``:root`` block of the tokens that have a value."""
    lines = [f"  {t.name}: {t.value};" for t in tokens.values() if t.value is not None]
    return ":root {\n" + "\n".join(lines) + "\n}"


# ------------------------------------------------------------------ contrast (WCAG 2.1)

_HEX = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def parse_hex(value: str) -> tuple[int, int, int]:
    if not _HEX.match(value):
        raise ThemeError(f"not a hex colour: {value!r}")
    digits = value[1:]
    if len(digits) == 3:
        digits = "".join(c * 2 for c in digits)
    return int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16)


def relative_luminance(value: str) -> float:
    def channel(c: int) -> float:
        s = c / 255
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(c) for c in parse_hex(value))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(foreground: str, background: str) -> float:
    a, b = relative_luminance(foreground), relative_luminance(background)
    lighter, darker = max(a, b), min(a, b)
    return (lighter + 0.05) / (darker + 0.05)


@dataclass(frozen=True)
class ContrastResult:
    foreground: str
    background: str
    minimum: float
    what: str
    ratio: float | None  # None when a token has no value yet

    @property
    def status(self) -> Literal["pass", "fail", "unresolved"]:
        if self.ratio is None:
            return "unresolved"
        return "pass" if self.ratio >= self.minimum else "fail"


def check_contrast(
    tokens: Mapping[str, Token] = TOKENS,
    pairs: Sequence[tuple[str, str, float, str]] = CONTRAST_PAIRS,
) -> list[ContrastResult]:
    results = []
    for fg, bg, minimum, what in pairs:
        a, b = value_of(fg, tokens), value_of(bg, tokens)
        ratio = contrast_ratio(a, b) if a is not None and b is not None else None
        results.append(ContrastResult(fg, bg, minimum, what, ratio))
    return results


# ------------------------------------------------------------------ stylesheet


def stylesheet_text(path: Path = STYLESHEET) -> str:
    return path.read_text(encoding="utf-8")


def inject() -> None:
    """Emit the one stylesheet (call once, at the top of ``app.py``).

    Streamlit drops elements a run does not emit again, so this runs on every script run; it
    emits a single element and is called from one place.
    """
    import streamlit as st

    st.markdown(f"<style>\n{stylesheet_text()}\n</style>", unsafe_allow_html=True)


def canvas_aspect(width: int, height: int) -> None:
    """Give the drawing canvas the image's aspect ratio (the only per-image style).

    The chart fills its container, so the container's shape decides the picture's shape. The two
    numbers are integers from the decoded image, never user text.
    """
    import streamlit as st

    if not (isinstance(width, int) and isinstance(height, int) and width > 0 and height > 0):
        raise ThemeError("the canvas needs positive integer pixel sizes")
    # Vega keeps 6px of the width and 26px of the height for itself, so the plot is exactly the
    # image's shape when the chart is that much larger than the plot.
    css = (
        '[class*="st-key-ps-canvas"] > [data-testid="stElementContainer"] '
        f"{{ height: calc((100cqw - 6px) * {height} / {width} + 26px); }}"
    )
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
