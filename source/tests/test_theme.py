"""theme.py and styles.css: tokens, mirror, no guessed colour, contrast (SPEC §15.1, §15.7)."""

from __future__ import annotations

import re

import pytest

import theme
from config import SOURCE_DIR
from theme import Token

SPEC_COLOR_TOKENS = {
    "--ps-amethyst", "--ps-amethyst-active", "--ps-on-amethyst", "--ps-on-amethyst-muted",
    "--ps-on-amethyst-accent", "--ps-primary", "--ps-primary-hover", "--ps-primary-soft",
    "--ps-primary-border-hover", "--ps-focus", "--ps-chart-bar", "--ps-chart-bar-hover",
    "--ps-canvas", "--ps-surface", "--ps-surface-subtle", "--ps-border", "--ps-border-subtle",
    "--ps-border-strong", "--ps-text", "--ps-text-body", "--ps-text-muted", "--ps-success",
    "--ps-success-bg", "--ps-success-dot", "--ps-warning", "--ps-warning-bg", "--ps-danger",
    "--ps-danger-bg", "--ps-chip-ke", "--ps-chip-ke-bg", "--ps-chip-lesco", "--ps-chip-lesco-bg",
    "--ps-chip-iesco", "--ps-chip-iesco-bg",
}  # fmt: skip
CSS = theme.STYLESHEET.read_text(encoding="utf-8")


def test_every_spec_token_is_in_the_registry() -> None:
    assert set(theme.TOKENS) >= SPEC_COLOR_TOKENS
    assert all(re.fullmatch(r"--ps-[a-z0-9-]+", n) for n in theme.TOKENS)


def test_the_scale_is_the_design_scale() -> None:
    v = theme.SCALE_VALUES
    assert [v[f"--ps-size-{n}"] for n in (12, 14, 16, 20, 24, 32)] == [
        f"{n}px" for n in (12, 14, 16, 20, 24, 32)
    ]
    assert [v[f"--ps-space-{n}"] for n in (1, 2, 3, 4, 5, 6, 8, 10)] == [
        f"{n}px" for n in (4, 8, 12, 16, 20, 24, 32, 40)
    ]
    assert v["--ps-radius-chip"] == "6px" and v["--ps-radius-control"] == "8px"
    assert v["--ps-radius-card"] == "12px" and v["--ps-radius-pill"] == "999px"
    assert v["--ps-fs-hero"] == "40px" and v["--ps-fs-page"] == "26px"
    assert v["--ps-duration"] == "160ms" and v["--ps-target"] == "44px"
    assert v["--ps-ease"] == "cubic-bezier(0.22, 0.61, 0.36, 1)"
    assert v["--ps-focus-ring"] == "3px" and v["--ps-leading-body"] == "1.5"
    assert "sans-serif" in v["--ps-font"]


def test_no_web_font_is_requested_anywhere() -> None:
    assert "@import" not in CSS and "@font-face" not in CSS and "url(" not in CSS
    config = CONFIG
    assert "fontFaces" not in config and "http" not in config


CONFIG = (SOURCE_DIR / ".streamlit" / "config.toml").read_text(encoding="utf-8")


def tokens_css() -> dict[str, str]:
    """``--ps-*: #hex`` pairs read from the stored handoff file (the only colour source)."""
    text = (SOURCE_DIR / "eval" / "ui" / "design-handoff" / "tokens.css").read_text("utf-8")
    return {n: v.lower() for n, v in re.findall(r"(--ps-[a-z0-9-]+):\s*(#[0-9a-fA-F]{6})", text)}


def test_the_tokens_are_the_handoff_tokens_and_none_are_unresolved() -> None:
    handoff = tokens_css()
    assert len(handoff) == len(SPEC_COLOR_TOKENS) == 34
    for name, value in handoff.items():
        assert theme.value_of(name) == value, name
    assert set(handoff) == SPEC_COLOR_TOKENS
    assert theme.unresolved() == [] and frozenset() == theme.OPTIONAL_TOKENS


def test_no_colour_literal_outside_the_approved_palette_in_the_css_or_config() -> None:
    allowed = set(tokens_css().values())
    assert {c.lower() for c in re.findall(r"#[0-9a-fA-F]{3,8}\b", CSS)} <= allowed
    no_shadow_token = "\n".join(
        ln
        for ln in CSS.splitlines()
        if not ln.lstrip().startswith(("--ps-shadow-hover:", "--ps-amethyst-hover:"))
    )
    assert not re.search(r"hsla?\(|rgba?\(", no_shadow_token)  # only the design's shadow token
    found = {c.lower() for c in re.findall(r"#[0-9a-fA-F]{6}\b", CONFIG)}
    assert found <= allowed
    assert {"#4f50d8", "#201b4e", "#eeedef", "#fdfcfd", "#211f26"} <= found


def test_streamlit_config_carries_the_primary_colour_and_the_10_mb_upload_limit() -> None:
    assert re.search(r'(?m)^primaryColor\s*=\s*"#4f50d8"', CONFIG)
    assert re.search(r"(?m)^maxUploadSize\s*=\s*10\s*$", CONFIG)
    assert re.search(r"(?ms)^\[server\].*?^maxUploadSize", CONFIG)


def test_the_font_is_the_system_stack_with_no_font_file() -> None:
    stack = theme.SCALE_VALUES["--ps-font"]
    assert stack == (
        '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif'
    )
    assert not [
        p
        for p in (SOURCE_DIR / "assets").iterdir()
        if p.suffix in {".woff", ".woff2", ".ttf", ".otf"}
    ]


def test_require_refuses_a_token_without_a_value() -> None:
    with pytest.raises(theme.ThemeError, match="UNVERIFIED"):
        theme.require("--ps-not-a-token")
    assert theme.require("--ps-primary") == "#4f50d8"


def test_css_root_mirrors_the_registry_exactly() -> None:
    match = re.search(r":root \{.*?\n\}", CSS, re.S)
    assert match is not None and match.group(0) == theme.css_variables()
    assert CSS.count(":root {") == 1


def test_css_uses_only_defined_variables_and_never_a_fallback_colour() -> None:
    used = set(re.findall(r"var\((--ps-[a-z0-9-]+)", CSS))
    assert used <= set(theme.TOKENS), used - set(theme.TOKENS)
    assert not re.findall(r"var\(--ps-[a-z0-9-]+\s*,", CSS)  # no fallback value anywhere
    assert used >= {"--ps-amethyst", "--ps-primary", "--ps-focus", "--ps-canvas", "--ps-surface"}


def test_the_css_only_uses_tokens_that_have_a_value() -> None:
    used = set(re.findall(r"var\((--ps-[a-z0-9-]+)", CSS))
    assert not {
        n
        for n in used
        if n in theme.TOKENS and theme.value_of(n) is None and n in theme.SCALE_VALUES
    }
    assert not used & theme.OPTIONAL_TOKENS


def test_css_is_the_only_stylesheet_and_has_no_gradients_or_long_motion() -> None:
    assert "gradient" not in CSS
    assert not re.search(r"transition[^;]*\b(?:[2-9]\d\d|\d{4,})ms", CSS)
    assert "prefers-reduced-motion: reduce" in CSS
    assert "tabular-nums" in CSS and "focus-visible" in CSS
    assert list((SOURCE_DIR / "assets").glob("*.css")) == [theme.STYLESHEET]


def test_motion_is_switched_off_for_reduced_motion() -> None:
    blocks = re.findall(r"@media \(prefers-reduced-motion: reduce\) \{.*?\n\}", CSS, re.S)
    assert blocks
    off = "\n".join(blocks)
    for selector in (".ps-lift:hover", ".ps-answer", "stFileUploaderDropzone", "stBaseButton"):
        assert selector in off, selector
    assert "animation: none" in off and "transform: none" in off


def test_streamlit_internals_use_testids_roles_and_generated_key_classes_in_one_block() -> None:
    marker = CSS.index("Streamlit internals")
    block, before = CSS[marker:], CSS[:marker]
    assert "[data-testid=" in block and "[data-testid=" not in before
    assert "[role=" not in before and ".st-key-" not in before and "[class*=" not in before
    # no BaseWeb or emotion class names anywhere; only the generated st-key-* classes
    assert not re.search(r"\.st-(?!key-)[a-z]", CSS) and not re.search(
        r"\.css-|\.e[a-z0-9]{6,}", CSS
    )
    assert "stSidebarCollapseButton" in block  # only its icon colour is touched


def test_the_tab_bar_sticks_to_the_top_now_the_header_reserves_no_height() -> None:
    rule = re.search(r"\.st-key-ps-tabs \[role=\"tablist\"\] \{(.*?)\}", CSS, re.S)
    assert rule is not None
    body = rule.group(1)
    assert "position: sticky" in body and "top: 0" in body
    assert "z-index: 10" in body and "var(--ps-canvas)" in body and "var(--ps-border)" in body
    assert "-3px 0 var(--ps-primary)" in CSS and '[aria-selected="true"]' in CSS
    assert theme.SCALE_VALUES["--ps-header-height"] == "3.75rem"


def test_the_focus_ring_is_a_primary_line_inside_the_3px_halo() -> None:
    assert "outline: 2px solid var(--ps-primary)" in CSS
    assert (
        "0 0 0 var(--ps-focus-ring) var(--ps-focus)" in CSS
        and theme.SCALE_VALUES["--ps-focus-ring"] == "3px"
    )
    assert "outline-color: var(--ps-on-amethyst)" in CSS  # on the amethyst sidebar
    assert ":focus-within" in CSS and ":focus-visible" in CSS


# ------------------------------------------------------------------ contrast


def test_contrast_calculator_matches_wcag_reference_values() -> None:
    assert theme.contrast_ratio("#000000", "#ffffff") == pytest.approx(21.0)
    assert theme.contrast_ratio("#ffffff", "#ffffff") == pytest.approx(1.0)
    assert theme.contrast_ratio("#767676", "#ffffff") == pytest.approx(4.54, abs=0.01)
    assert theme.contrast_ratio("#777777", "#ffffff") < 4.5
    assert theme.contrast_ratio("#fff", "#000") == pytest.approx(21.0)
    with pytest.raises(theme.ThemeError):
        theme.parse_hex("navy")


def test_every_text_and_background_pair_in_use_passes_wcag_aa() -> None:
    results = theme.check_contrast()
    assert len(results) == len(theme.CONTRAST_PAIRS) >= 20
    assert [r.what for r in results if r.status != "pass"] == []
    by_what = {r.what: r for r in results}
    assert by_what["body text on the canvas"].ratio == pytest.approx(8.07, abs=0.01)
    assert by_what["meta text on a card"].ratio == pytest.approx(4.96, abs=0.01)
    assert by_what["white text on a primary button"].ratio == pytest.approx(5.91, abs=0.01)
    assert by_what["text on amethyst"].ratio == pytest.approx(15.45, abs=0.01)
    assert by_what["muted text on amethyst"].ratio == pytest.approx(7.57, abs=0.01)
    assert by_what["accent icon and word on amethyst"].ratio == pytest.approx(6.85, abs=0.01)
    assert all(r.minimum >= 3.0 for r in results)


def test_pairs_the_design_does_not_bring_to_the_minimum_are_pinned() -> None:
    results = {r.what: r for r in theme.check_contrast(pairs=theme.BELOW_MINIMUM_PAIRS)}
    expected = {
        "meta text on the canvas (use the body colour)": 4.35,
        "white text on #6366f1 (never used)": 4.36,
        "status dot on a card (a dot, never text)": 2.92,
        "card border (decorative hairline)": 1.35,
        "input and drop zone outline": 1.64,
        "focus halo alone on a card": 1.26,
        "chart history bar on a card": 1.67,
    }
    assert set(results) == set(expected)
    for what, ratio in expected.items():
        r = results[what]
        assert r.status == "fail" and r.ratio == pytest.approx(ratio, abs=0.02), what


def test_text_never_uses_the_colours_the_design_forbids_for_text() -> None:
    for token in ("--ps-primary-border-hover", "--ps-success-dot", "--ps-chart-bar"):
        for line in CSS.splitlines():
            if "--ps-shadow" in line or ":root" in line or line.startswith("  --ps-"):
                continue
            assert not re.search(rf"(?<![-a-z]){{1}}color:\s*var\({token}\)", line), line


def test_meta_text_is_never_set_on_the_canvas_in_the_css() -> None:
    # muted text is 4.35:1 on the canvas, so page-level rules use the body colour instead
    for selector in (
        ".ps-purpose",
        ".ps-section-sub",
        ".ps-caption",
        '.st-key-ps-tabs [role="tab"]',
    ):
        i = CSS.index(selector)
        rule = CSS[i : CSS.index("}", i)]
        assert "--ps-text-muted" not in rule, selector


def test_contrast_check_passes_and_fails_with_synthetic_tokens() -> None:
    tokens = {
        "--ps-text": Token("--ps-text", "neutral", "#111111", ""),
        "--ps-surface": Token("--ps-surface", "neutral", "#ffffff", ""),
        "--ps-border-strong": Token("--ps-border-strong", "neutral", "#eeeeee", ""),
        "--ps-surface-raised": Token("--ps-surface-raised", "neutral", "#ffffff", ""),
    }
    pairs = (
        ("--ps-text", "--ps-surface", 4.5, "body"),
        ("--ps-border-strong", "--ps-surface-raised", 3.0, "boundary"),
        ("--ps-accent", "--ps-surface", 3.0, "missing"),
    )
    by_what = {r.what: r for r in theme.check_contrast(tokens, pairs)}
    assert by_what["body"].status == "pass"
    assert by_what["boundary"].status == "fail"  # #eee on white is below 3:1
    assert by_what["missing"].status == "unresolved"


def test_09e_no_skeleton_shimmer_or_pulse_and_hover_differs_from_active() -> None:
    lowered = CSS.lower()
    assert "skel" not in lowered and "shimmer" not in lowered and "pulse" not in lowered
    assert "infinite" not in lowered  # no looping animation
    assert CSS.count("dashed") == 1  # the drop zone only, no card outline
    assert theme.value_of("--ps-amethyst-hover") != theme.value_of("--ps-amethyst-active")
    hover = re.search(r'stSidebarNavLink"\]:hover \{([^}]*)\}', CSS)
    active = re.search(r'stSidebarNavLink"\]\[aria-current="page"\] \{([^}]*)\}', CSS)
    assert hover and active and "font-weight" not in hover.group(1)
    assert "--ps-amethyst-hover" in hover.group(1) and "--ps-amethyst-active" in active.group(1)


def test_09e_the_dropzone_text_and_the_10_mb_limit_agree() -> None:
    assert "up to 10 MB" in CSS and "maxUploadSize = 10" in CONFIG
    assert "Drag a bill image here" in CSS and "min-height: 220px" in CSS


def test_09e_logo_colours_are_design_tokens() -> None:
    allowed = set(tokens_css().values())
    for name in ("logo.svg", "logo-icon.svg"):
        svg = (SOURCE_DIR / "assets" / name).read_text(encoding="utf-8")
        assert {c.lower() for c in re.findall(r"#[0-9a-fA-F]{6}\b", svg)} <= allowed, name


def test_the_streamlit_header_is_transparent_and_out_of_the_flow() -> None:
    rule = re.search(r'\[data-testid="stHeader"\] \{(.*?)\}', CSS, re.S)
    assert rule is not None
    assert "background: transparent" in rule.group(1) and "position: fixed" in rule.group(1)
    assert CSS.index('[data-testid="stHeader"]') > CSS.index("Streamlit internals")


def test_the_verification_card_has_20px_padding_and_inset_dividers() -> None:
    card = re.search(r"\.st-key-verify \{(.*?)\}", CSS, re.S)
    assert card is not None and "padding: var(--ps-space-5)" in card.group(1)
    row = re.search(r"\.ps-checklist \.ps-check \{(.*?)\}", CSS)
    assert row is not None and "padding: 14px 0" in row.group(1)  # the card's padding is the inset
    assert theme.SCALE_VALUES["--ps-space-5"] == "20px"
