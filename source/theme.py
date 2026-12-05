"""Design tokens and stylesheet loading for the UI (SPEC §15.1, §15.2).

The token *names* and the scale come from the SPEC. A colour token whose value the SPEC does not
give, and that Ali has not supplied, has ``value=None``: it is reported by ``unresolved()``, it
is never written to the page, and nothing here substitutes a guessed colour. To resolve a
token, set its value in ``COLOR_VALUES`` below (and record where it came from in
``eval/ui/brand-reference.md``).

``inject()`` emits ``assets/styles.css`` once per script run. The page text uses a system sans-serif
stack; no web font is requested.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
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


# Colour values. ``None`` = not established by any evidence yet (UNVERIFIED).
# Resolved values come from the Pulse reference (https://pulse.10pearls.com/v2/home, read
# 2026-12-05 from Ali's browser inspection); sources and mapping are in eval/ui/brand-reference.md.
COLOR_VALUES: dict[str, str | None] = {
    "--ps-navy": None,
    "--ps-navy-strong": None,
    "--ps-accent": None,
    "--ps-accent-2": None,
    "--ps-white": "#ffffff",
    "--ps-surface": "#eff3f8",
    "--ps-surface-raised": "#ffffff",
    "--ps-border": "#dfe7ef",
    "--ps-text": "#212529",
    "--ps-text-muted": None,
    "--ps-text-subtle": None,
    "--ps-success": None,
    "--ps-success-bg": None,
    "--ps-warning": None,
    "--ps-warning-bg": None,
    "--ps-danger": None,
    "--ps-danger-bg": None,
    "--ps-info": None,
    "--ps-info-bg": None,
    "--ps-focus": None,
}

_COLOR_ROLES: dict[str, tuple[Role, str]] = {
    "--ps-navy": ("brand", "primary deep navy (sourced)"),
    "--ps-navy-strong": ("brand", "darker navy variant (sourced, if present)"),
    "--ps-accent": ("brand", "primary brand accent (sourced)"),
    "--ps-accent-2": ("brand", "second accent, only if the site clearly uses one"),
    "--ps-white": ("neutral", "white"),
    "--ps-surface": ("neutral", "page background"),
    "--ps-surface-raised": ("neutral", "cards"),
    "--ps-border": ("neutral", "1 px borders"),
    "--ps-text": ("neutral", "body text"),
    "--ps-text-muted": ("neutral", "secondary text"),
    "--ps-text-subtle": ("neutral", "tertiary text"),
    "--ps-success": ("semantic", "success"),
    "--ps-success-bg": ("semantic", "success tint"),
    "--ps-warning": ("semantic", "warning"),
    "--ps-warning-bg": ("semantic", "warning tint"),
    "--ps-danger": ("semantic", "error"),
    "--ps-danger-bg": ("semantic", "error tint"),
    "--ps-info": ("semantic", "information"),
    "--ps-info-bg": ("semantic", "information tint"),
    "--ps-focus": ("focus", "keyboard focus ring, at least 3:1 against adjacent colours"),
}

# Colour tokens the SPEC makes optional: leaving one unset is not a gap.
OPTIONAL_TOKENS = frozenset({"--ps-accent-2"})

# SPEC §15.1 scale and typography. Values are the SPEC's own, except where noted in
# ``eval/ui/brand-reference.md`` (the shadow opacity and the font stacks).
# "Proxima Nova" is the font the 10Pearls Pulse site names (--bs-body-font-family). It is a
# reference only: no font file is downloaded or bundled, so it applies only where the reader has
# it installed; otherwise the system stack that follows is used (the families Pulse lists in
# --font-family).
_SYSTEM_SANS = (
    '"Proxima Nova", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", '
    "Arial, sans-serif"
)
_SYSTEM_MONO = 'ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace'

SCALE_VALUES: dict[str, str] = {
    "--ps-font-family": _SYSTEM_SANS,
    "--ps-font-mono": _SYSTEM_MONO,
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
    "--ps-space-6": "24px",
    "--ps-space-8": "32px",
    "--ps-space-12": "48px",
    "--ps-space-16": "64px",
    "--ps-radius-control": "6px",
    "--ps-radius-card": "12px",
    "--ps-border-width": "1px",
    "--ps-shadow-1": "0 1px 2px rgb(0 0 0 / 6%)",
    "--ps-shadow-2": "0 4px 16px rgb(0 0 0 / 8%)",
    "--ps-content-max": "1200px",
    "--ps-transition": "150ms",
}

TOKENS: dict[str, Token] = {
    **{
        name: Token(name, _COLOR_ROLES[name][0], COLOR_VALUES[name], _COLOR_ROLES[name][1])
        for name in COLOR_VALUES
    },
    **{name: Token(name, "scale", value, "SPEC §15.1") for name, value in SCALE_VALUES.items()},
}

# Text/background and boundary pairs whose contrast is checked (SPEC §15.7): (foreground,
# background, minimum ratio, what it is). Pairs with an unresolved token are reported, not skipped.
CONTRAST_PAIRS: tuple[tuple[str, str, float, str], ...] = (
    ("--ps-text", "--ps-surface", 4.5, "body text on page"),
    ("--ps-text", "--ps-surface-raised", 4.5, "body text on card"),
    ("--ps-text-muted", "--ps-surface-raised", 4.5, "secondary text on card"),
    ("--ps-text-subtle", "--ps-surface-raised", 4.5, "tertiary text on card"),
    ("--ps-white", "--ps-navy", 4.5, "white text on navy"),
    ("--ps-white", "--ps-navy-strong", 4.5, "white text on dark navy"),
    ("--ps-navy", "--ps-surface-raised", 4.5, "navy text on card"),
    ("--ps-success", "--ps-success-bg", 4.5, "success text on tint"),
    ("--ps-warning", "--ps-warning-bg", 4.5, "warning text on tint"),
    ("--ps-danger", "--ps-danger-bg", 4.5, "error text on tint"),
    ("--ps-info", "--ps-info-bg", 4.5, "information text on tint"),
    ("--ps-border", "--ps-surface-raised", 3.0, "card boundary"),
    ("--ps-focus", "--ps-surface", 3.0, "focus ring on page"),
    ("--ps-focus", "--ps-surface-raised", 3.0, "focus ring on card"),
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


def check_contrast(tokens: Mapping[str, Token] = TOKENS) -> list[ContrastResult]:
    results = []
    for fg, bg, minimum, what in CONTRAST_PAIRS:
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
