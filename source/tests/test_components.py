"""components.py: escaping, formatting, wording and structure (SPEC §15.2, §15.8, §15.9 item 6)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

import components as ui
import theme
from config import SOURCE_DIR

HOSTILE = "<script>alert(1)</script> & \"q\" 's'"
ESCAPED = "&lt;script&gt;alert(1)&lt;/script&gt; &amp; &quot;q&quot; &#x27;s&#x27;"


def all_builders() -> list[str]:
    return [
        ui.badge(HOSTILE),
        ui.app_header([(HOSTILE, "info")]),
        ui.page_title(HOSTILE, HOSTILE),
        ui.section(HOSTILE, HOSTILE),
        ui.kpi_card(HOSTILE, HOSTILE, HOSTILE),
        ui.info_card(HOSTILE, HOSTILE),
        ui.banner("warning", HOSTILE, HOSTILE),
        ui.empty_state(HOSTILE, HOSTILE, HOSTILE),
        ui.error_state(HOSTILE, HOSTILE, HOSTILE, HOSTILE),
        ui.data_table([HOSTILE], [[HOSTILE]], caption=HOSTILE),
        ui.answer_card(HOSTILE, HOSTILE, source="model", alternatives=[HOSTILE]),
    ]


@pytest.mark.parametrize("html", all_builders())
def test_every_dynamic_value_is_escaped(html: str) -> None:
    assert "<script" not in html and "alert(1)</script>" not in html
    assert ESCAPED in html


def test_html_is_one_unindented_block_so_markdown_cannot_turn_it_into_code() -> None:
    for html in [
        *all_builders(),
        ui.stepper(),
        ui.privacy_notice(),
        ui.privacy_notice(compact=True),
    ]:
        assert "\n" not in html and not html.startswith(" ")


def test_a_free_form_answer_is_text_never_markup() -> None:
    html = ui.answer_card("Q", '<img src=x onerror="steal()">', source="model")
    assert "<img" not in html and "&lt;img" in html and "Model-written" in html


def test_unknown_kinds_are_refused() -> None:
    with pytest.raises(ui.ComponentError):
        ui.badge("x", "loud")  # type: ignore[arg-type]
    with pytest.raises(ui.ComponentError):
        ui.banner("fatal", "x")  # type: ignore[arg-type]
    with pytest.raises(ui.ComponentError):
        ui.answer_card("q", "a", source="guess")  # type: ignore[arg-type]
    with pytest.raises(ui.ComponentError):
        ui.stepper({"Launch": "done"})
    with pytest.raises(ui.ComponentError):
        ui.stepper({"Decode": "stuck"})  # type: ignore[dict-item]


def test_status_is_never_colour_only() -> None:
    for kind in ("success", "warning", "danger", "info", "neutral"):
        html = ui.badge("Label", kind)
        assert "Label" in html and 'aria-hidden="true"' in html
    for kind in ("success", "warning", "error", "info"):
        html = ui.banner(kind, "Title")  # type: ignore[arg-type]
        assert "Title" in html and 'aria-hidden="true"' in html
    html = ui.stepper({"Decode": "done", "Redact": "active", "Review": "failed"})
    assert all(word in html for word in ("Done", "In progress", "Failed", "Pending"))
    assert html.count('aria-current="step"') == 1


def test_stepper_has_the_six_spec_steps_in_order() -> None:
    html = ui.stepper()
    positions = [html.index(f"<span>{name}</span>") for name in ui.STEPS]
    assert ui.STEPS == ("Decode", "Redact", "Review", "Extract", "Validate", "Answer")
    assert positions == sorted(positions)


def test_banners_announce_errors_and_warnings_as_alerts() -> None:
    assert 'role="alert"' in ui.banner("error", "x") and 'role="alert"' in ui.banner("warning", "x")
    assert 'role="status"' in ui.banner("success", "x") and 'role="status"' in ui.banner(
        "info", "x"
    )


def test_error_state_has_next_step_and_collapsed_technical_details() -> None:
    html = ui.error_state("Title", "What happened", "Do this", "stack-ish")
    assert "What to do next:" in html and "<details" in html and "open" not in html
    assert "Technical details" in html
    assert "<details" not in ui.error_state("Title", "What", "Next")


def test_data_table_right_aligns_numbers_and_scrolls_inside_its_card() -> None:
    html = ui.data_table(
        ["Label", "Amount"], [["A", "PKR 1.00"]], right_aligned=[1], emphasized_rows=[0]
    )
    assert 'class="ps-right"' in html and "ps-emphasis" in html and "ps-table-wrap" in html
    assert 'scope="col"' in html
    with pytest.raises(ui.ComponentError):
        ui.data_table(["A", "B"], [["only one"]])


def test_privacy_texts_are_the_spec_wording_verbatim() -> None:
    assert ui.PRIVACY_NOTICE.startswith(
        "Images are masked on this computer before anything is sent:"
    )
    assert ui.PRIVACY_NOTICE.endswith("personal information you are not willing to review.")
    assert "Don't upload" in ui.PRIVACY_NOTICE  # the straight apostrophe
    assert ui.DETECTION_LIMITATION.endswith("the image is blocked and never sent.")
    full = ui.privacy_notice()
    assert "Don&#x27;t upload" in full  # escaped, not altered
    compact = ui.privacy_notice(compact=True)
    assert "Learn more" in compact and "Don&#x27;t upload" in compact


def test_the_header_names_the_product_in_text_with_no_logo_asset() -> None:
    html = ui.app_header([("Model: x", "info")])
    assert "PearlSense AI" in html and "<img" not in html and "<svg" not in html


def test_kpi_primary_and_hint() -> None:
    assert "ps-kpi-primary" in ui.kpi_card("L", "V", primary=True)
    assert "ps-kpi-hint" not in ui.kpi_card("L", "V")


# ------------------------------------------------------------------ formatting


def test_pkr_format() -> None:
    assert ui.format_pkr(Decimal("1234.5")) == "PKR 1,234.50"
    assert ui.format_pkr(0) == "PKR 0.00"
    assert ui.format_pkr("12345678.9") == "PKR 12,345,678.90"
    assert ui.format_pkr(Decimal("-5")) == "-PKR 5.00"
    assert ui.format_pkr(None) == "Not shown on the bill"
    for bad in ("abc", "NaN", "Infinity"):
        with pytest.raises(ui.ComponentError):
            ui.format_pkr(bad)


def test_month_format() -> None:
    assert ui.format_month("2025-09") == "September 2025"
    assert ui.format_month("2025-09-30") == "September 2025"
    assert ui.format_month(date(2026, 1, 5)) == "January 2026"
    assert ui.format_month(None) == "Not shown on the bill"
    for bad in ("2025-13", "Sep 25", ""):
        with pytest.raises(ui.ComponentError):
            ui.format_month(bad)


# ------------------------------------------------------------------ chart

SYNTHETIC = {"--ps-navy": "#000011", "--ps-accent": "#ff0022", "--ps-border": "#cccccc",
             "--ps-text-muted": "#333333"}  # fmt: skip
ROWS = [{"month": "2025-08", "units": 100}, {"month": "2025-09", "units": 120, "current": True}]


def test_chart_is_styled_from_the_tokens_it_is_given() -> None:
    spec = ui.consumption_chart(ROWS, palette=SYNTHETIC).to_dict()
    scale = spec["encoding"]["color"]["scale"]
    assert scale["domain"] == ["History", "Current month"]
    assert scale["range"] == ["#000011", "#ff0022"]
    assert spec["config"]["axis"]["gridColor"] == "#cccccc"
    values = spec["datasets"][next(iter(spec["datasets"]))]
    assert [v["Month"] for v in values] == ["August 2025", "September 2025"]
    assert [v["Period"] for v in values] == ["History", "Current month"]


def test_chart_never_guesses_a_colour() -> None:
    with pytest.raises(theme.ThemeError, match="UNVERIFIED"):
        ui.consumption_chart(ROWS, palette={})


def test_no_component_emits_an_inline_style_or_script() -> None:
    chart_free = [
        *all_builders(),
        ui.stepper(),
        ui.privacy_notice(),
        ui.privacy_notice(compact=True),
    ]
    for html in chart_free:
        assert "style=" not in html and "<script" not in html and "javascript:" not in html


def test_app_py_holds_no_style_strings_or_html() -> None:
    source = (SOURCE_DIR / "app.py").read_text(encoding="utf-8")
    assert "style" not in source.replace("styles", "").lower().replace("theme.inject", "")
    assert "unsafe_allow_html" not in source and "<" not in source.replace("->", "")
