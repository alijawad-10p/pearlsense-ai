"""components.py: escaping, formatting, wording and structure (SPEC §15.2, §15.8, §15.9 item 6)."""

from __future__ import annotations

import json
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
        ui.page_title(HOSTILE, HOSTILE, (HOSTILE, "info")),
        ui.sidebar_status(HOSTILE),
        ui.process_strip([HOSTILE]),
        ui.anchor(HOSTILE),
        ui.chip(HOSTILE, "teal"),
        ui.icon_tile(HOSTILE, "amber"),
        ui.kpi_card(HOSTILE, HOSTILE, HOSTILE, (HOSTILE, "blue")),
        ui.hero(HOSTILE, HOSTILE, HOSTILE, [(HOSTILE, "blue")]),
        ui.caption(HOSTILE),
        ui.sample_card(HOSTILE, HOSTILE),
        ui.process_steps({HOSTILE: "done"}),
        ui.page_title(HOSTILE, HOSTILE),
        ui.section(HOSTILE, HOSTILE),
        ui.kpi_card(HOSTILE, HOSTILE, HOSTILE),
        ui.info_card(HOSTILE, HOSTILE),
        ui.banner("warning", HOSTILE, HOSTILE),
        ui.empty_state(HOSTILE, HOSTILE, HOSTILE, "teal"),
        ui.error_state(HOSTILE, HOSTILE),
        ui.data_table([HOSTILE], [[HOSTILE]], caption=HOSTILE),
        ui.answer_text(HOSTILE, source="model"),
        ui.message_text(HOSTILE),
        ui.hero(HOSTILE, HOSTILE, HOSTILE),
        ui.steps_strip([(HOSTILE, HOSTILE)]),
        ui.summary_hero(HOSTILE, HOSTILE, HOSTILE, [(HOSTILE, HOSTILE)], [(HOSTILE, "info")]),
        ui.card_grid([ui.kpi_card(HOSTILE, HOSTILE, HOSTILE)]),
        ui.region_row(1, HOSTILE, HOSTILE),
        ui.checklist([(HOSTILE, HOSTILE, False)]),
        ui.queue([(HOSTILE, HOSTILE, "ok")]),
        ui.error_state(HOSTILE, HOSTILE, blocked=True),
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
        ui.privacy_strip(),
        ui.privacy_card(),
        ui.preview_cards(),
        ui.empty_state("t", "b", "receipt_long"),
    ]:
        assert "\n" not in html and not html.startswith(" ")


def test_a_free_form_answer_is_text_never_markup() -> None:
    html = ui.answer_text('<img src=x onerror="steal()">', source="model")
    assert "<img" not in html and "&lt;img" in html and "Model-written" in html


def test_unknown_kinds_are_refused() -> None:
    with pytest.raises(ui.ComponentError):
        ui.badge("x", "loud")  # type: ignore[arg-type]
    with pytest.raises(ui.ComponentError):
        ui.banner("fatal", "x")  # type: ignore[arg-type]
    with pytest.raises(ui.ComponentError):
        ui.answer_text("a", source="guess")  # type: ignore[arg-type]
    with pytest.raises(ui.ComponentError):
        ui.queue([("a", "b", "stuck")])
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
    assert "ps-step-failed" in html and ">close<" in html  # the danger step has an x icon
    assert all(word in html for word in ("Done", "Stopped", "Pending"))
    assert html.count('aria-current="step"') == 1


def test_stepper_has_the_six_spec_steps_in_order() -> None:
    html = ui.stepper()
    positions = [
        html.index(f'<span class="ps-step-label">{ui.STEP_LABELS.get(name, name)}</span>')
        for name in ui.STEPS
    ]
    assert ui.STEPS == ("Decode", "Redact", "Review", "Extract", "Validate", "Answer")
    assert positions == sorted(positions) and html.count("<li ") == 6


def test_stepper_states_are_written_as_text_with_the_real_redact_count() -> None:
    html = ui.stepper(
        {"Decode": "done", "Redact": "done", "Review": "active"}, {"Redact": "2 masked"}
    )
    assert "2 masked" in html and "Your turn" in html and html.count("Pending") == 3
    assert html.count('aria-current="step"') == 1 and html.count("ps-step-done") == 2
    assert html.count("ps-step-joined") == 1  # only the Redact connector joins two done steps
    assert ">check<" in html  # a done step shows a check, not its number
    assert "Step 3 of 6 · Review" in html and 'value="2"' in html and 'max="6"' in html
    assert "Step 1 of 6 · Upload" in ui.stepper()
    assert 'ps-step-label">Upload<' in ui.stepper() and 'ps-step-label">Decode<' not in ui.stepper()
    done = ui.stepper(dict.fromkeys(ui.STEPS, "done"))
    assert "Step 6 of 6 · Answer" in done and 'value="6"' in done
    with pytest.raises(ui.ComponentError):
        ui.stepper(details={"Nope": "x"})


def test_the_mask_canvas_maps_scales_to_image_pixels_with_a_reversed_y_and_a_brush() -> None:
    from PIL import Image

    spec = ui.mask_canvas(Image.new("RGB", (80, 60)), (80, 60), [(1, 2, 30, 40)]).to_dict()
    text = json.dumps(spec)
    assert '"domain": [0, 80]' in text and '"domain": [60, 0]' in text  # y reversed
    assert spec["params"][0]["name"] == ui.SELECTION_NAME == "brush"
    assert spec["params"][0]["select"]["type"] == "interval"
    assert "#c42828" in text and "Masked area 1" in text  # the danger outline and the label
    assert spec["width"] == "container" and spec["height"] == "container"


def test_the_canvas_image_is_downscaled_for_transport_only() -> None:
    from PIL import Image

    big = ui._data_uri(Image.new("RGB", (3000, 1500)))
    assert big.startswith("data:image/png;base64,")
    import base64
    import io

    shown = Image.open(io.BytesIO(base64.b64decode(big.split(",", 1)[1])))
    assert shown.size == (ui.CANVAS_MAX_PX, ui.CANVAS_MAX_PX // 2)


def test_banners_announce_errors_and_warnings_as_alerts() -> None:
    assert 'role="alert"' in ui.banner("error", "x") and 'role="alert"' in ui.banner("warning", "x")
    assert 'role="status"' in ui.banner("success", "x") and 'role="status"' in ui.banner(
        "info", "x"
    )


def test_error_state_is_a_title_and_one_sentence_only() -> None:
    html = ui.error_state("Title", "One sentence.")
    assert html.count("<p ") == 2 and "<details" not in html and "What to do next" not in html
    assert "Technical details" not in html and 'role="alert"' in html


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


def test_the_page_header_puts_the_title_and_pill_on_one_row_and_the_subtitle_below() -> None:
    head = ui.page_title("Dashboard", "One line.", ("Gemini · free tier · masking on", "success"))
    assert head.count("ps-badge ") == 1 and "ps-badge-success" in head and "<h1" in head
    row = head[head.index("ps-page-row") : head.index("</header>")]
    assert "<h1" in row and "ps-badge" in row and head.index("ps-purpose") > head.index("ps-badge")
    assert "ps-chip" in ui.page_title("Bill", provider="IESCO") and "ps-chip" not in head
    assert "ps-badge" not in ui.page_title("Dashboard")  # the pill is optional
    assert not hasattr(ui, "sidebar_brand") and not hasattr(ui, "app_header")  # st.logo owns it


def test_kpi_hint_is_optional_and_a_grid_wraps_cards() -> None:
    assert "ps-kpi-hint" not in ui.kpi_card("L", "V")
    assert "ps-kpi-hint" in ui.kpi_card("L", "V", "h")
    grid = ui.card_grid([ui.kpi_card("A", "1"), ui.kpi_card("B", "2")])
    assert grid.startswith('<div class="ps-grid">') and grid.count("ps-kpi-label") == 2


def test_the_strip_is_one_line_with_the_card_summary() -> None:
    html = ui.privacy_strip()
    assert "<details" not in html and html.count("Private by design.") == 1
    assert ui._e(ui.PRIVACY_CARD_SUMMARY) in html
    assert ui.DETECTION_SHORT in ui.DETECTION_SHORT and len(ui.DETECTION_SHORT) < 100


def test_a_blocked_error_state_has_its_own_icon_and_class() -> None:
    blocked, failed = ui.error_state("t", "w", blocked=True), ui.error_state("t", "w")
    assert (
        "ps-banner-blocked" in blocked
        and ">block<" in blocked
        and "ps-banner-blocked" not in failed
    )
    assert 'role="alert"' in blocked


def test_queue_and_checklist_write_the_state_as_text() -> None:
    html = ui.queue([("a", "", s) for s in ("queued", "running", "ok", "review", "failed")])
    assert all(w in html for w in ("Queued", "Reading now", "Read", "Needs review", "Failed"))
    assert html.count('aria-current="step"') == 1
    checks = ui.checklist([("x", "1 of 1", True), ("y", "0 of 1", False)])
    assert "Pass" in checks and "Fail" in checks and 'aria-hidden="true"' in checks


def test_plain_markdown_escapes_every_punctuation_mark() -> None:
    assert ui.plain_markdown("*a* [b](c) :red[d] $x$ <i>") == (
        "\\*a\\* \\[b\\]\\(c\\) \\:red\\[d\\] \\$x\\$ \\<i\\>"
    )
    assert ui.plain_markdown("Plain words 123") == "Plain words 123"


# ------------------------------------------------------------------ formatting


def test_pkr_format() -> None:
    assert ui.format_pkr(Decimal("1234.5")) == "PKR 1,234.50"
    assert ui.format_pkr(0) == "PKR 0.00"
    assert ui.format_pkr("12345678.9") == "PKR 12,345,678.90"
    assert ui.format_pkr(Decimal("-5")) == "PKR 5.00 credit"  # never a leading minus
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

SYNTHETIC = {
    "--ps-chart-bar": "#000011",
    "--ps-primary": "#ff0022",
    "--ps-border": "#cccccc",
    "--ps-text-body": "#112233",
    "--ps-surface": "#fafafa",
}
ROWS = [{"month": "2025-08", "units": 100}, {"month": "2025-09", "units": 120, "current": True}]


def test_chart_is_styled_from_the_tokens_it_is_given() -> None:
    spec = ui.consumption_chart(ROWS, palette=SYNTHETIC).to_dict()
    scale = spec["encoding"]["color"]["scale"]
    assert scale["domain"] == ["History", "Current month"]
    assert scale["range"] == ["#000011", "#ff0022"]
    assert spec["config"]["axis"]["gridColor"] == "#cccccc"
    assert spec["config"]["axis"]["labelColor"] == "#112233"
    assert spec["config"]["view"]["fill"] == "#fafafa"
    values = spec["datasets"][next(iter(spec["datasets"]))]
    assert [v["Month"] for v in values] == ["August 2025", "September 2025"]
    assert [v["Period"] for v in values] == ["History", "Current month"]


def test_chart_has_hover_highlight_and_a_tooltip_for_month_units_and_amount() -> None:
    rows = [{**r, "amount": "PKR 9.00"} for r in ROWS]
    spec = ui.consumption_chart(rows, palette=SYNTHETIC).to_dict()
    assert [t["field"] for t in spec["encoding"]["tooltip"]] == ["Month", "Units", "Amount"]
    assert spec["params"][0]["name"] == "hover" and "opacity" in spec["encoding"]
    values = spec["datasets"][next(iter(spec["datasets"]))]
    assert [v["Amount"] for v in values] == ["PKR 9.00", "PKR 9.00"]


def test_chart_never_guesses_a_colour(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(theme, "value_of", lambda _name, _tokens=None: None)
    with pytest.raises(theme.ThemeError, match="UNVERIFIED"):
        ui.consumption_chart(ROWS)


def test_chart_renders_from_the_approved_palette() -> None:
    spec = ui.consumption_chart(ROWS).to_dict()
    assert spec["encoding"]["color"]["scale"]["range"] == ["#bbc3fb", "#4f50d8"]


def test_no_component_emits_an_inline_style_or_script() -> None:
    chart_free = [
        *all_builders(),
        ui.stepper(),
        ui.privacy_notice(),
        ui.privacy_strip(),
        ui.privacy_card(),
        ui.preview_cards(),
        ui.empty_state("t", "b", "receipt_long"),
    ]
    for html in chart_free:
        assert "style=" not in html and "<script" not in html and "javascript:" not in html


def test_app_py_holds_no_style_strings_or_html() -> None:
    source = (SOURCE_DIR / "app.py").read_text(encoding="utf-8")
    assert "style" not in source.replace("styles", "").lower().replace("theme.inject", "")
    assert "unsafe_allow_html" not in source and "<" not in source.replace("->", "")


def test_badge_row_escapes_and_wraps_chips() -> None:
    html = ui.badge_row([(HOSTILE, "warning"), ("Ok", "success")])
    assert ESCAPED in html and "<script" not in html and html.count("ps-badge ") == 2
    assert "\n" not in html


def test_date_format() -> None:
    assert ui.format_date(date(2025, 9, 5)) == "5 September 2025"
    assert ui.format_date(None) == "Not shown on the bill"


def test_chips_tiles_and_provider_tints() -> None:
    assert 'class="ps-chip ps-chip-teal"' in ui.chip("LESCO", "teal")
    assert "ps-tile-amber" in ui.icon_tile("x", "amber") and 'aria-hidden="true"' in ui.icon_tile(
        "x", "blue"
    )
    assert ui.PROVIDER_TINTS == {"KE": "blue", "LESCO": "teal", "IESCO": "amber"}
    with pytest.raises(ui.ComponentError):
        ui.chip("x", "red")  # type: ignore[arg-type]
    html = ui.hero("e", "t", "b", [("KE", "blue"), ("LESCO", "teal"), ("IESCO", "amber")])
    assert html.count("ps-chip ") == 3 and "ps-hero-accent" not in html
    accent = ui.hero("e", "Read in", "b", accent="seconds", actions=True)
    assert 'ps-hero-accent">seconds' in accent and accent.count("ps-btn ") == 2
    assert 'href="#ps-upload"' in accent and 'href="#ps-samples"' in accent


def test_kpi_icon_tile_is_optional() -> None:
    assert "ps-tile" not in ui.kpi_card("L", "V") and "ps-tile-teal" in ui.kpi_card(
        "L", "V", icon=("U", "teal")
    )
    assert "ps-lift" in ui.kpi_card("L", "V")


def test_empty_state_is_a_tile_one_title_one_line_and_has_no_skeleton() -> None:
    html = ui.empty_state("No bill loaded", "Upload a bill.", "receipt_long", "blue")
    assert "ps-tile-blue" in html and ">receipt_long<" in html and html.count("<p") == 2
    inner = ui.empty_state("t", "b", "chat_bubble", card=False)
    assert inner.startswith('<div class="ps-empty-inner">') and "ps-card" not in inner
    assert not hasattr(ui, "skeleton")


def test_process_steps_mark_each_state_as_text_and_reject_unknown_states() -> None:
    html = ui.process_steps(
        {"Masking": "done", "Extracting": "active", "Validating": "pending", "Answering": "failed"}
    )
    assert all(w in html for w in ("Done", "In progress", "Pending", "Failed"))
    assert "ps-run-done" in html and html.count('aria-current="step"') == 1
    with pytest.raises(ui.ComponentError):
        ui.process_steps({"Masking": "stuck"})  # type: ignore[dict-item]


def test_the_sample_card_and_privacy_card_use_the_design_copy() -> None:
    card = ui.sample_card("LESCO", "Sample LESCO bill")
    assert "Sample LESCO bill" in card and "Training set · masked preview first" in card
    assert "ps-chip-teal" in card and "<img" not in card
    privacy = ui.privacy_card()
    assert "Private by design." in privacy and "Privacy and detection limits" in privacy
    assert privacy.count("Private by design.") == 1 and "ps-tile-teal" in privacy
    assert all(ui._e(b) in privacy for b in ui.PRIVACY_CARD_BULLETS)


def test_the_dashboard_previews_are_four_static_cards_with_the_design_lines() -> None:
    html = ui.preview_cards()
    assert html.count("ps-card ps-preview") == 4 and html.count("ps-tile ") == 4
    for line in (
        "Amount due before and after the due date",
        "Units consumed this month",
        "When to pay to avoid the late amount",
        "Arithmetic checks on the printed figures",
    ):
        assert line in html
    assert "skel" not in html and 'aria-hidden="true"' in html


def test_process_strip_lists_the_steps_with_a_check_each() -> None:
    html = ui.process_strip(["Masking", "Extracting"])
    assert "Bill decoded" in html and html.count("ps-check-badge") == 2


def test_the_sidebar_status_is_a_dot_with_words() -> None:
    html = ui.sidebar_status("Masking on", "success")
    assert "Masking on" in html and 'class="ps-dot"' in html and "ps-dot-col" in html


def test_checklist_is_one_card_whose_state_is_the_shared_badge() -> None:
    html = ui.checklist([("x", "1 of 1", True), ("y", "0 of 1", False)])
    assert html.count("ps-badge ") == 2 and "ps-badge-success" in html and "ps-badge-danger" in html
    assert html.count('class="ps-checklist"') == 1 and "\n" not in html and "style=" not in html


def test_kpi_tiles_accept_the_warning_and_danger_tints_only_from_the_list() -> None:
    assert "ps-tile-danger" in ui.kpi_card("Failed", "2", icon=("error", "danger"))
    assert "ps-tile-warning" in ui.kpi_card("Need review", "1", icon=("flag", "warning"))
    with pytest.raises(ui.ComponentError):
        ui.icon_tile("flag", "red")  # type: ignore[arg-type]


def test_flags_cell_is_a_dash_for_none_and_a_warning_badge_listing_checks() -> None:
    assert "\N{EN DASH}" in ui.flags_cell(()) and "ps-muted" in ui.flags_cell(())
    one = ui.flags_cell((("C4", "Charges add up to total"),))
    assert "C4 \u00b7 Charges add up to total" in one and "ps-badge-warning" in one
    assert "<details" not in one and "title=" not in one  # one flag is spelled out on one line
    two = ui.flags_cell((("C1", "Late-payment tiers"), ("N3", "x")))
    assert "2 flags<" in two and 'title="C1, N3"' in two and "<details" not in two
    assert "<script" not in ui.flags_cell((("C1", HOSTILE),)) and ESCAPED in ui.flags_cell(
        (("C1", HOSTILE),)
    )
    assert "1 flag<" in ui.flags_cell((), 1)  # a count with no names still shows the badge


def test_a_table_shows_html_cells_as_markup_and_other_cells_escaped() -> None:
    html = ui.data_table(["A", "B"], [[ui.flags_cell(()), HOSTILE]])
    assert '<span class="ps-muted"' in html and ESCAPED in html and "<script" not in html
