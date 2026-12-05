"""theme.py and styles.css: tokens, mirror, no guessed colour, contrast (SPEC §15.1, §15.7)."""

from __future__ import annotations

import re

import pytest

import theme
from config import SOURCE_DIR
from theme import Token

SPEC_COLOR_TOKENS = {
    "--ps-navy", "--ps-navy-strong", "--ps-accent", "--ps-accent-2", "--ps-white", "--ps-surface",
    "--ps-surface-raised", "--ps-border", "--ps-text", "--ps-text-muted", "--ps-text-subtle",
    "--ps-success", "--ps-success-bg", "--ps-warning", "--ps-warning-bg", "--ps-danger",
    "--ps-danger-bg", "--ps-info", "--ps-info-bg", "--ps-focus",
}  # fmt: skip
CSS = theme.STYLESHEET.read_text(encoding="utf-8")


def test_every_spec_token_is_in_the_registry() -> None:
    assert set(theme.TOKENS) >= SPEC_COLOR_TOKENS
    assert all(re.fullmatch(r"--ps-[a-z0-9-]+", n) for n in theme.TOKENS)


def test_the_scale_is_the_spec_scale() -> None:
    v = theme.SCALE_VALUES
    assert [v[f"--ps-size-{n}"] for n in (12, 14, 16, 20, 24, 32)] == [
        f"{n}px" for n in (12, 14, 16, 20, 24, 32)
    ]
    assert [v[f"--ps-space-{n}"] for n in (1, 2, 3, 4, 6, 8, 12, 16)] == [
        f"{n}px" for n in (4, 8, 12, 16, 24, 32, 48, 64)
    ]
    assert v["--ps-radius-control"] == "6px" and v["--ps-radius-card"] == "12px"
    assert v["--ps-border-width"] == "1px" and v["--ps-content-max"] == "1200px"
    assert v["--ps-leading-body"] == "1.5" and v["--ps-leading-heading"] == "1.25"
    assert v["--ps-transition"] == "150ms"
    assert "sans-serif" in v["--ps-font-family"]


def test_no_web_font_is_requested_anywhere() -> None:
    assert "@import" not in CSS and "@font-face" not in CSS and "url(" not in CSS
    config = (SOURCE_DIR / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    assert "fontFaces" not in config and "http" not in config


# Values with evidence (brand-reference.md). Nothing else may be filled in without it.
EVIDENCED = {
    "--ps-white": "#ffffff",
    "--ps-surface": "#eff3f8",
    "--ps-surface-raised": "#ffffff",
    "--ps-border": "#dfe7ef",
    "--ps-text": "#212529",
}
# Required tokens with no supporting evidence: they must stay unset (UNVERIFIED).
UNVERIFIED = {
    "--ps-navy", "--ps-navy-strong", "--ps-accent", "--ps-text-muted", "--ps-text-subtle",
    "--ps-success", "--ps-success-bg", "--ps-warning", "--ps-warning-bg", "--ps-danger",
    "--ps-danger-bg", "--ps-info", "--ps-info-bg", "--ps-focus",
}  # fmt: skip


def test_only_evidenced_colours_are_set_and_the_rest_stay_unverified() -> None:
    resolved = {n: theme.value_of(n) for n in SPEC_COLOR_TOKENS if theme.value_of(n) is not None}
    assert resolved == EVIDENCED
    assert set(theme.unresolved()) == UNVERIFIED
    assert set(theme.unresolved()) | set(EVIDENCED) | theme.OPTIONAL_TOKENS == SPEC_COLOR_TOKENS
    assert "--ps-accent-2" in theme.OPTIONAL_TOKENS and theme.value_of("--ps-accent-2") is None


def test_no_unevidenced_colour_literal_in_the_css_or_streamlit_config() -> None:
    assert {c.lower() for c in re.findall(r"#[0-9a-fA-F]{3,8}\b", CSS)} <= set(EVIDENCED.values())
    assert not re.search(r"(?<!rgb\(0 0 0 )/ |hsla?\(|rgba\(", CSS)  # no other colour literal
    config = (SOURCE_DIR / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    found = {c.lower() for c in re.findall(r"#[0-9a-fA-F]{6}\b", config)}
    assert found == {"#eff3f8", "#ffffff", "#212529"}
    assert not re.search(r"(?m)^primaryColor\s*=", config)  # the brand primary is UNVERIFIED


def test_the_font_reference_is_proxima_nova_with_the_system_stack_and_no_font_file() -> None:
    stack = theme.SCALE_VALUES["--ps-font-family"]
    assert stack.startswith('"Proxima Nova", ') and stack.endswith("sans-serif")
    assert "-apple-system" in stack and "Segoe UI" in stack
    assert not [
        p
        for p in (SOURCE_DIR / "assets").iterdir()
        if p.suffix in {".woff", ".woff2", ".ttf", ".otf"}
    ]


def test_require_refuses_an_unresolved_token() -> None:
    with pytest.raises(theme.ThemeError, match="UNVERIFIED"):
        theme.require("--ps-navy")
    assert theme.require("--ps-white") == "#ffffff"


def test_css_root_mirrors_the_registry_exactly() -> None:
    match = re.search(r":root \{.*?\n\}", CSS, re.S)
    assert match is not None and match.group(0) == theme.css_variables()
    assert CSS.count(":root {") == 1


def test_css_uses_only_defined_variables_and_never_a_fallback_colour() -> None:
    used = set(re.findall(r"var\((--ps-[a-z0-9-]+)", CSS))
    assert used <= set(theme.TOKENS), used - set(theme.TOKENS)
    fallbacks = re.findall(r"var\(--ps-[a-z0-9-]+\s*,\s*([^)]*)\)", CSS)
    assert fallbacks == ["currentColor"]  # only the focus ring, so it stays visible while unset
    # every registry token is either used or deliberately reserved
    assert used >= {"--ps-navy", "--ps-accent", "--ps-focus", "--ps-surface", "--ps-text"}


def test_css_is_the_only_stylesheet_and_has_no_gradients_or_long_motion() -> None:
    assert "gradient" not in CSS
    assert not re.search(r"transition[^;]*\b(?:[2-9]\d\d|\d{4,})ms", CSS)
    assert "prefers-reduced-motion: reduce" in CSS
    assert "tabular-nums" in CSS and "focus-visible" in CSS
    assert list((SOURCE_DIR / "assets").glob("*.css")) == [theme.STYLESHEET]


def test_streamlit_internals_are_overridden_by_data_testid_in_one_block() -> None:
    marker = CSS.index("Streamlit internals")
    block, before = CSS[marker:], CSS[:marker]
    assert "[data-testid=" in block and "[data-testid=" not in before
    assert not re.search(r"(?m)^\s*(?:\.st-|\.css-|\.e[a-z0-9]{6,})", CSS)
    assert "stSidebarCollapseButton" not in block  # the collapse control stays


# ------------------------------------------------------------------ contrast


def test_contrast_calculator_matches_wcag_reference_values() -> None:
    assert theme.contrast_ratio("#000000", "#ffffff") == pytest.approx(21.0)
    assert theme.contrast_ratio("#ffffff", "#ffffff") == pytest.approx(1.0)
    assert theme.contrast_ratio("#767676", "#ffffff") == pytest.approx(4.54, abs=0.01)
    assert theme.contrast_ratio("#777777", "#ffffff") < 4.5
    assert theme.contrast_ratio("#fff", "#000") == pytest.approx(21.0)
    with pytest.raises(theme.ThemeError):
        theme.parse_hex("navy")


def test_real_contrast_results_report_the_failure_and_never_pass_unresolved_pairs() -> None:
    by_what = {r.what: r for r in theme.check_contrast()}
    assert len(by_what) == len(theme.CONTRAST_PAIRS)
    assert by_what["body text on page"].status == "pass"
    assert by_what["body text on card"].status == "pass"
    ratio = by_what["body text on page"].ratio
    assert ratio is not None and ratio == pytest.approx(13.84, abs=0.01)
    # Pulse's own card border is a decorative hairline: 1.25:1, below the 3:1 SPEC §15.7 asks of
    # UI boundaries. Reported, not adjusted (see brand-reference.md); Ali decides.
    border = by_what["card boundary"]
    assert border.status == "fail" and border.ratio == pytest.approx(1.25, abs=0.01)
    unresolved = {r.what for r in by_what.values() if r.status == "unresolved"}
    assert len(unresolved) == len(theme.CONTRAST_PAIRS) - 3


def test_contrast_check_passes_and_fails_with_synthetic_tokens() -> None:
    tokens = {
        "--ps-text": Token("--ps-text", "neutral", "#111111", ""),
        "--ps-surface": Token("--ps-surface", "neutral", "#ffffff", ""),
        "--ps-border": Token("--ps-border", "neutral", "#eeeeee", ""),
        "--ps-surface-raised": Token("--ps-surface-raised", "neutral", "#ffffff", ""),
    }
    by_what = {r.what: r for r in theme.check_contrast(tokens)}
    assert by_what["body text on page"].status == "pass"
    assert by_what["card boundary"].status == "fail"  # #eee on white is below 3:1
    assert by_what["focus ring on page"].status == "unresolved"


def test_the_focus_ring_stays_visible_while_the_focus_token_is_unverified() -> None:
    rule = re.search(r"outline: 2px solid var\(--ps-focus, currentColor\)", CSS)
    assert rule is not None and theme.value_of("--ps-focus") is None
