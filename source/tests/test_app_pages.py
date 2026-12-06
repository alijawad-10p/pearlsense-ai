"""Page tests (SPEC §15.4, §18.5, stage 9b): AppTest over the real pages with fakes.

A page is rendered by importing ``app`` and calling its page function, so the sidebar and
``st.navigation`` are not needed. The session is pre-seeded where a test needs a bill or an
upload. Settings, the registry and detection are patched: no test reads ``.env`` or reaches a model.
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from streamlit.testing.v1 import AppTest
from support import ScriptedModels, bills_folder, client_error, make_extractor, reply, settings
from test_exporter import write_templates
from test_freeform import FakeModels, client, ok
from test_ui_flow import IESCO, LESCO, approved, done, opened, output_state

import components as ui
import pii_detect
import ui_flow
from answers import MAX_QUESTION_CHARS
from config import ConfigError, ModelError, RedactionError, TemplateError
from ui_flow import Session

SCRIPT = (
    "import streamlit as st\nimport app\ngetattr(app, st.session_state.get('page', 'decode'))()\n"
)


@pytest.fixture(autouse=True)
def guarded(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*_a: object, **_k: object) -> None:
        raise AssertionError("settings, the registry or a model must not be reached here")

    import app

    monkeypatch.setattr(app, "_PAGES", {})  # no page registry: a "go to Results" just reruns
    monkeypatch.setattr(ui_flow, "load_settings", boom)
    monkeypatch.setattr(ui_flow, "load_config", lambda: SimpleNamespace(entries={}))
    monkeypatch.setattr(pii_detect, "detect_image", lambda _image: [])
    monkeypatch.setattr(ui_flow, "SAMPLE_DIR", Path("/nonexistent-samples"))


def page(name: str, session: Session | None = None) -> AppTest:
    at = AppTest.from_string(SCRIPT, default_timeout=30)
    at.session_state["page"] = name
    if session is not None:
        at.session_state[ui_flow.SESSION_KEY] = session
    at.run()
    assert not at.exception, at.exception
    return at


def text(at: AppTest) -> str:
    return " ".join([m.value for m in at.markdown] + [c.value for c in at.code])


def session_of(at: AppTest) -> Session:
    value = at.session_state[ui_flow.SESSION_KEY]
    assert isinstance(value, Session)
    return value


def use_fake_extraction(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, *script: Any
) -> ScriptedModels:
    models = ScriptedModels(*script)
    extractor, _ = make_extractor(tmp_path, models)
    monkeypatch.setattr(ui_flow, "load_settings", settings)
    monkeypatch.setattr(ui_flow, "_default_extractor_factory", lambda _s: extractor)
    return models


# ------------------------------------------------------------------ Dashboard: review and approval


def test_the_review_state_has_one_callout_and_only_the_approve_action() -> None:
    at = page("decode", opened())
    body = text(at)
    assert "Review the masked preview" in body
    assert "Nothing was masked automatically." in body and ui.REVIEW_HINT_NONE in body
    assert "0 regions masked" not in body and "Awaiting your review" not in body
    assert body.count("ps-banner ") == 1  # one message, not three
    assert "ps-banner-warning" in body and "Masked areas (0)" in body
    assert "Drag over anything personal to hide it." in body
    assert at.button(key="approve").disabled is False
    assert at.button(key="approve").proto.type == "primary"
    assert "extract" not in {b.key for b in at.button}  # no disabled Extract before approval
    assert "Your turn" in body and "0 masked" in body  # the stepper's current step and Redact count
    assert len(at.get("arrow_chart")) + len(at.get("vega_lite_chart")) == 1  # the drawing canvas
    assert len(at.get("image")) == 0  # the preview is the canvas, nothing else shows a bill


def test_detected_regions_get_the_info_callout_and_a_row_each() -> None:
    session = opened()
    ui_flow.add_region(session, (0, 0, 20, 12), "person_name")
    at = page("decode", session)
    body = text(at)
    assert "ps-banner-info" in body and ui.REVIEW_HINT in body and "Masked areas (1)" in body
    assert "Person name" in body and ui.size_label(20, 12) in body and "1 masked" in body
    assert at.button(key="remove_region_1").label == "Remove"


def test_approving_swaps_the_slot_to_extract_and_a_region_change_withdraws_it() -> None:
    at = page("decode", opened())
    at.button(key="approve").click().run()
    assert not at.exception and "Preview approved" in text(at)
    assert (
        at.button(key="extract").proto.type == "primary"
        and at.button(key="extract").disabled is False
    )
    assert "approve" not in {b.key for b in at.button}  # the same slot, one primary action
    assert session_of(at).upload is not None and session_of(at).upload.approved  # type: ignore[union-attr]

    at.number_input(key="box_x1").set_value(20)
    at.number_input(key="box_y1").set_value(12)
    at.button(key="add_region").click().run()
    assert not at.exception and "ps-banner-info" in text(at)
    assert (
        "extract" not in {b.key for b in at.button} and at.button(key="approve").disabled is False
    )
    assert "Person name" not in text(at) and "Personal detail" in text(at)  # the default reason

    at.button(key="approve").click().run()
    assert at.button(key="extract").disabled is False
    at.button(key="remove_region_1").click().run()  # removing a region also withdraws approval
    assert "extract" not in {b.key for b in at.button}


def test_a_bad_region_shows_a_warning_and_keeps_the_approval() -> None:
    at = page("decode", approved())
    at.button(key="add_region").click().run()  # x0=x1=0: an empty box
    assert not at.exception and "That input cannot be used" in text(at)
    assert at.button(key="extract").disabled is False


def test_remove_this_image_returns_to_the_upload_state() -> None:
    at = page("decode", opened())
    at.button(key="reset_upload").click().run()
    assert session_of(at).upload is None and "Read any electricity bill in" in text(at)


def test_a_blocked_detection_shows_the_gate_and_offers_no_extract() -> None:
    blocked = Session(blocked="text recognition is not available")
    ui_flow.fail(blocked, "upload", RedactionError("text recognition is not available"))
    at = page("decode", blocked)
    body = text(at)
    assert (
        "Blocked: the image cannot be sent" in body and "text recognition is not available" in body
    )
    assert "ps-banner-blocked" in body and "Try another image" in body
    assert [b.key for b in at.button] == []  # no Extract, no Approve


def test_the_upload_card_states_the_detection_limits_and_privacy_notice() -> None:
    body = text(page("decode"))
    assert ui._e(ui.PRIVACY_CARD_SUMMARY) in body
    assert all(ui._e(b) in body for b in ui.PRIVACY_CARD_BULLETS)
    assert "Don&#x27;t upload bills" not in body  # the full notice lives on the privacy page
    assert len(at_uploaders(page("decode"))) == 1


def at_uploaders(at: AppTest) -> list[Any]:
    return list(at.get("file_uploader"))


# ------------------------------------------------------------------ Dashboard: extraction


def test_extract_runs_only_on_the_click_and_shows_the_overview(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    models = use_fake_extraction(monkeypatch, tmp_path, reply(IESCO))
    at = page("decode", approved())
    assert models.calls == []  # loading the page made no request
    at.button(key="extract").click().run()
    assert not at.exception and len(models.calls) == 1
    body = text(at)
    assert session_of(at).result is not None and session_of(at).upload is None
    assert "Total charges" not in body  # no result content on this page
    assert "Provider not cross-checked" not in body
    again = page("results", session_of(at))  # navigating never re-extracts
    assert len(models.calls) == 1 and len(again.tabs) == 5
    assert "Provider not cross-checked" in text(again)


def test_a_missing_key_shows_a_clear_error_state_and_makes_no_request(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    models = use_fake_extraction(monkeypatch, tmp_path, reply(IESCO))
    monkeypatch.setattr(
        ui_flow, "load_settings", _raiser(ConfigError("GEMINI_API_KEY", "set your Gemini API key"))
    )
    at = page("decode", approved())
    at.button(key="extract").click().run()
    body = text(at)
    assert "Gemini isn&#x27;t set up correctly" in body and "GEMINI_API_KEY" not in body
    assert "Technical details" not in body and models.calls == []
    assert session_of(at).result is None and at.button(key="extract").disabled is True
    assert "Available after you restart the app" in body  # a rejected key keeps it off


def test_a_model_failure_shows_an_error_state_and_keeps_the_approval(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    use_fake_extraction(monkeypatch, tmp_path, client_error())
    at = page("decode", approved())
    at.button(key="extract").click().run()
    assert "Couldn&#x27;t read this bill" in text(at)
    assert session_of(at).result is None and at.button(key="extract").disabled is False


def _raiser(exc: Exception) -> Any:
    def raise_it(*_a: object, **_k: object) -> None:
        raise exc

    return raise_it


# ------------------------------------------------------------------ Overview and Bill details


def test_results_lead_with_the_header_the_kpis_and_no_dashboard_extras(tmp_path: Path) -> None:
    body = text(page("results", done(tmp_path)))
    for label in ("Payable", "Units", "Due date", "Checks"):
        assert label in body
    assert "checks passed" not in body and "UPLOAD_" not in body and "Bill extracted" in body
    assert "IESCO bill · September 2026" in body.split("</header>")[0]  # provider and month
    assert 'class="ps-hero' not in body and "Insights" not in body
    assert body.index("ps-title-group") < body.index('class="ps-grid"')


def test_results_has_the_five_tabs_and_the_exact_level1_json(tmp_path: Path) -> None:
    session = done(tmp_path)
    at = page("results", session)
    assert [t.label for t in at.tabs] == [
        ":material/dashboard: Overview", ":material/forum: Questions",
        ":material/data_object: Level 1 JSON", ":material/fact_check: Checks",
        ":material/history: History",
    ]  # fmt: skip
    assert session.result is not None
    assert [c.value for c in at.code] == [ui_flow.level1_json(session.result)]
    body = text(at)
    assert "Total charges (printed)" in body and "Units, last 12 months" in body
    assert "No fuel adjustment" in body
    assert len(at.get("download_button")) == 1  # Level 1 JSON download (copy icon is on the code)
    assert session.result is not None
    assert [c.value for c in at.code] == [ui_flow.level1_json(session.result)]
    body = text(at)
    assert "Total charges (printed)" in body and "Consumption history" in body
    assert "No fuel adjustment" in body


def test_the_history_chart_renders_in_the_neutral_palette_beside_its_table(tmp_path: Path) -> None:
    from factories import hist, make_bill

    payload = make_bill(
        provider="IESCO", units_consumed="100",
        history=[hist("Aug 26", "90", "900"), hist("Jul 26", "80", "800")],
    ).model_dump_json()  # fmt: skip
    at = page("results", done(tmp_path, payload))
    body = text(at)
    assert len(at.get("vega_lite_chart")) == 1 and "Chart unavailable" not in body
    assert "August 2026" in body and "Payment not shown on the bill" in body


def test_the_charges_tab_draws_a_bar_per_charge_and_keeps_the_printed_table(
    tmp_path: Path,
) -> None:
    from factories import charge, make_bill

    payload = make_bill(
        provider="IESCO", units_consumed="100",
        charges=[charge("energy", "750", "Energy *cost*"), charge("fixed", "250")],
    ).model_dump_json()  # fmt: skip
    session = done(tmp_path, payload)
    at = page("results", session)
    bars = at.get("progress")
    assert len(bars) == 2 and [b.proto.value for b in bars] == [75, 25]
    assert "Energy \\*cost\\*" in bars[0].proto.text  # punctuation is escaped, shown literally
    assert "PKR 750.00" in bars[0].proto.text and "Total charges (printed)" in text(at)


def test_the_checks_tab_lists_the_checks_that_ran_as_a_checklist(tmp_path: Path) -> None:
    at = page("results", done(tmp_path))
    body = text(at)
    assert "A flag means two figures disagree; values are never changed." in body
    assert "Each check compares the bill with itself." not in body
    assert any(e.label.startswith("Not applicable (") for e in at.expander)


def test_flagged_checks_read_as_plain_sentences_with_an_amber_warning_icon() -> None:
    assert ui_flow.flag_sentence("sum of charges: 100 != 90") == (
        "Charges sum to 100; printed total 90."
    )
    assert ui_flow.flag_sentence("date order: 2026-02-01 <= 2026-01-01") == (
        "Date order: 2026-02-01 <= 2026-01-01."
    )
    html = ui.checklist([("A", "x", False)], fail_label="Flag", fail_kind="warning")
    assert "ps-check-warn" in html and ">warning<" in html and ">close<" not in html


def test_results_shows_an_empty_state_without_a_bill(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(ui_flow, "sample_bills", lambda: [Path("sample-ke.png")])
    for name in ("results",):
        body = text(page(name))
        assert "No bill loaded" in body and "Decode a bill or try a sample." in body
        assert "What will appear here" not in body and "skel" not in body
        assert "ps-empty-inner" in body and "ps-card ps-empty" not in body
        assert "empty_upload_" not in body  # the buttons are widgets, not markup
    for name, key in (("results", "results"),):
        at = page(name)
        buttons = {b.key: b for b in at.button}
        primary, secondary = buttons[f"empty_upload_{key}"], buttons[f"empty_sample_{key}"]
        assert (primary.label, secondary.label) == ("Decode a bill", "Try a sample bill")
        assert primary.proto.type == "primary" and secondary.proto.type == "secondary"


# ------------------------------------------------------------------ Ask about this bill


def test_the_ask_page_offers_suggested_questions_the_text_only_notice_and_a_chat_input(
    tmp_path: Path,
) -> None:
    at = page("results", done(tmp_path))
    body = text(at)
    texts = ui_flow.question_texts()
    (pills,) = at.button_group
    assert [o.content for o in pills.proto.options] and len(pills.proto.options) == 12
    assert len(texts) == 12 and pills.proto.default == []
    assert not [b for b in at.button if b.key and b.key.startswith("chip-")]
    assert ui.TEXT_ONLY_NOTICE in body and "Pick a question to see the answer." in body
    assert at.chat_input(key="free_question").max_chars == MAX_QUESTION_CHARS == 500
    assert len(at.get("chat_message")) == 0


def pick(at: AppTest, qid: str) -> None:
    (pills,) = at.button_group
    pills.set_value(qid).run()


def test_a_standard_question_is_answered_in_the_conversation_without_a_model(
    tmp_path: Path,
) -> None:
    session = done(tmp_path)
    at = page("results", session)  # the guard fixture fails on settings, the registry or a model
    pick(at, "Q4")
    assert not at.exception and "Tap a chip above" not in text(at)
    roles = [getattr(m, "name", "") for m in at.get("chat_message")]
    assert roles == ["user", "assistant"]
    body = text(at)
    assert "Calculated from the bill" in body
    assert ui_flow.question_texts()["Q4"].replace("'", "&#x27;") in body
    assert [q.source for q in session_of(at).history] == ["calculated"]
    pick(at, "Q1")  # the second row too
    assert [q.source for q in session_of(at).history] == ["calculated", "calculated"]
    assert len(at.get("chat_message")) == 4


def test_a_free_form_answer_is_recorded_and_rendered_as_escaped_text(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    session = done(tmp_path)
    models = FakeModels(ok("<script>alert(1)</script> The bill is PKR 2,500."))
    fake_client, _ = client(tmp_path, models)
    monkeypatch.setattr(ui_flow, "load_settings", settings)
    monkeypatch.setattr(ui_flow, "_default_client_factory", lambda _s: fake_client)
    at = page("results", session)
    at.chat_input(key="free_question").set_value("What do I owe? <b>now</b>").run()
    body = text(at)
    assert not at.exception and len(models.calls) == 1
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in body and "<script>" not in body
    assert "&lt;b&gt;now&lt;/b&gt;" in body and "<b>now</b>" not in body  # the question too
    assert "Model-written" in body and "What do I owe?" in body
    assert [q.source for q in session_of(at).history] == ["model"]
    assert len(page("results", session_of(at)).get("chat_message")) == 2  # survives a navigation


def test_a_free_form_configuration_error_shows_a_state_and_makes_no_request(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    session = done(tmp_path)
    monkeypatch.setattr(
        ui_flow, "load_settings", _raiser(ConfigError("GEMINI_API_KEY", "set your Gemini API key"))
    )
    at = page("results", session)
    at.chat_input(key="free_question").set_value("hello").run()
    assert "Gemini isn&#x27;t set up correctly" in text(at) and session_of(at).history == []
    assert at.chat_input(key="free_question").disabled and "Available after you restart" in text(at)
    assert "ask" in session_of(at).failures


def test_the_free_form_input_enforces_the_length_limit(tmp_path: Path) -> None:
    at = page("results", done(tmp_path))
    assert at.chat_input(key="free_question").max_chars == MAX_QUESTION_CHARS == 500


def test_a_failure_is_shown_only_on_the_page_where_it_happened(tmp_path: Path) -> None:
    session = done(tmp_path)
    ui_flow.fail(session, "ask", ConfigError("GEMINI_API_KEY", "set your Gemini API key"))
    assert "Gemini isn&#x27;t set up correctly" in text(page("results", session))
    assert "Gemini isn&#x27;t set up correctly" not in text(page("decode", session))
    assert "Gemini isn&#x27;t set up correctly" not in text(page("batch", session))
    ui_flow.clear_failures(session, "ask")
    ui_flow.fail(session, "batch", TemplateError("the bills folder does not exist"))
    assert "does not exist" in text(page("batch", session))
    assert "does not exist" not in text(page("results", session))
    ui_flow.clear_failures(session, "batch")
    ui_flow.fail(session, "extract", ModelError("request failed"))
    assert "Couldn&#x27;t read this bill" not in text(page("results", session))
    assert "Couldn&#x27;t read this bill" not in text(page("batch", session))
    review = approved()
    ui_flow.fail(review, "extract", ModelError("request failed"))
    assert "Couldn&#x27;t read this bill" in text(page("decode", review))


def test_an_ask_error_does_not_turn_the_extract_step_into_a_failure() -> None:
    session = approved()
    ui_flow.fail(session, "ask", ModelError("x"))
    body = text(page("decode", session))
    assert "Failed" not in body and "Preview approved" in body


# ------------------------------------------------------------------ Batch results

BILLS = ("IESCO_0001", "LESCO_0002")


def batch_page(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, *script: Any
) -> tuple[AppTest, ScriptedModels, Path, Path]:
    folder, config = bills_folder(tmp_path, BILLS)
    templates = write_templates(tmp_path / "templates", list(BILLS))
    models = ScriptedModels(*script)
    extractor, _ = make_extractor(tmp_path, models)
    monkeypatch.setattr(ui_flow, "load_settings", settings)
    monkeypatch.setattr(ui_flow, "_default_extractor_factory", lambda _s: extractor)
    monkeypatch.setattr(ui_flow, "load_config", lambda: config)
    monkeypatch.setattr(ui_flow, "REQUIRED_BATCH_ROWS", (2, 24))
    return page("batch"), models, folder, templates


@pytest.fixture(autouse=True)
def _restore_batch_defaults() -> Iterator[None]:
    """The folder boxes are fixed (disabled), so a test picks folders by changing the defaults."""
    bills, templates = ui_flow.default_bills_dir, ui_flow.default_templates_dir
    yield
    ui_flow.default_bills_dir, ui_flow.default_templates_dir = bills, templates


def fill(at: AppTest, bills: object, templates: object) -> None:
    ui_flow.default_bills_dir = lambda: str(bills)
    ui_flow.default_templates_dir = lambda: str(templates)
    at.run()


def test_the_batch_page_starts_empty_and_makes_no_request() -> None:
    at = page("batch")
    body = text(at)
    assert "No batch run yet" in body and "temporary folder" not in body
    assert at.text_input[0].value == ui_flow.default_bills_dir()
    assert at.text_input[1].value == "source/data/templates"
    for box in (at.text_input[0], at.text_input[1]):
        assert box.disabled and "Fixed to the challenge test set" in str(box.help)
        assert not str(box.value).startswith("/")  # paths are shown relative to the repository


def test_a_batch_verifies_both_files_and_offers_downloads_without_touching_output(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    at, models, folder, templates = batch_page(monkeypatch, tmp_path, reply(IESCO), reply(LESCO))
    before = output_state()
    fill(at, folder, templates)
    at.button(key="generate_csvs").click().run()
    assert not at.exception and len(models.calls) == 2
    body = text(at)
    assert "Both files verified" in body and "2 of 2" in body and "24 of 24" in body
    assert "Verification summary" in body and "IESCO_0001" in body and "LESCO_0002" in body
    assert 'class="ps-checklist"' in body and "Every bill read and cross-checked" in body
    assert (
        "Bills read" in body
        and "Need review" in body
        and body.count("Pass") >= 4
        and "ps-badge-success" in body
    )
    assert len(at.get("progress")) == 0  # the live progress is gone once the results are shown
    assert "temporary folder" not in body
    assert len(at.get("download_button")) == 2
    assert output_state() == before
    outcome = session_of(at).batch
    assert outcome is not None and outcome.level1 and outcome.level2
    again = page("batch", session_of(at))  # the last batch survives navigation, no new requests
    assert "Verification summary" in text(again) and len(models.calls) == 2


class Holder:
    """A stand-in for ``st.empty()`` that records what the page writes into it."""

    def __init__(self) -> None:
        self.events: list[tuple[Any, ...]] = []

    def progress(self, value: float, text: str = "") -> None:
        self.events.append(("progress", round(value, 2), text))

    def markdown(self, html: str, **_kw: Any) -> None:
        self.events.append(("markdown", html))

    def empty(self) -> None:
        self.events.append(("empty",))


def queue_states(html: str) -> list[tuple[str, str]]:
    import re

    return re.findall(r'ps-queue-item ps-queue-(\w+)"[^>]*>.*?ps-queue-name">([^<]+)', html)


def test_the_live_queue_shows_the_next_bill_as_reading_before_it_starts(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import app

    _at, models, folder, templates = batch_page(monkeypatch, tmp_path, reply(IESCO), reply(LESCO))
    note, bar, listing = Holder(), Holder(), Holder()
    app._run_batch(Session(), str(folder), str(templates), (note, bar, listing))
    frames = [queue_states(e[1]) for e in listing.events if e[0] == "markdown"]
    assert frames == [
        [("running", "IESCO_0001"), ("queued", "LESCO_0002")],  # before the first bill starts
        [("ok", "IESCO_0001"), ("running", "LESCO_0002")],  # before the second starts
        [("ok", "IESCO_0001"), ("ok", "LESCO_0002")],
    ]
    assert [e[1:] for e in bar.events if e[0] == "progress"] == [
        (0.0, "0 of 2 bills read"), (0.5, "1 of 2 bills read"), (1.0, "2 of 2 bills read"),
    ]  # fmt: skip
    assert any("Keep this page open" in e[1] for e in note.events if e[0] == "markdown")
    assert all(h.events[-1] == ("empty",) for h in (note, bar, listing))
    assert len(models.calls) == 2


def test_a_failed_bill_shows_as_failed_in_the_live_queue_and_the_run_goes_on(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import app

    _at, _models, folder, templates = batch_page(
        monkeypatch, tmp_path, client_error(), reply(LESCO)
    )
    listing = Holder()
    app._run_batch(Session(), str(folder), str(templates), (Holder(), Holder(), listing))
    frames = [queue_states(e[1]) for e in listing.events if e[0] == "markdown"]
    assert frames[-1] == [("failed", "IESCO_0001"), ("ok", "LESCO_0002")]


def test_invalid_inputs_never_open_the_queue(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import app

    _at, models, _folder, templates = batch_page(monkeypatch, tmp_path, reply(IESCO))
    session, listing = Session(), Holder()
    app._run_batch(session, "", str(templates), (Holder(), Holder(), listing))
    assert [e for e in listing.events if e[0] == "markdown"] == [] and models.calls == []
    assert "batch" in session.failures


def test_a_provider_mismatch_is_shown_in_a_warning_banner(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    at, _models, folder, templates = batch_page(
        monkeypatch, tmp_path, reply(LESCO), reply(LESCO), reply(LESCO)
    )
    fill(at, folder, templates)
    at.button(key="generate_csvs").click().run()
    body = text(at)
    assert "Bills to review" in body and "IESCO_0001" in body and "some bills need review" in body
    assert "1 mismatched" in body and " flagged \u00b7 " in body


def test_invalid_batch_inputs_show_an_error_state_before_any_processing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    at, models, _folder, templates = batch_page(monkeypatch, tmp_path, reply(IESCO), reply(LESCO))
    fill(at, "", templates)
    at.button(key="generate_csvs").click().run()
    assert "The batch inputs are not valid" in text(at) and models.calls == []
    fill(at, tmp_path / "nowhere", templates)
    at.button(key="generate_csvs").click().run()
    assert "does not exist" in text(at) and models.calls == []
    assert session_of(at).batch is None and len(at.get("download_button")) == 0


def test_a_batch_configuration_error_shows_a_state_and_makes_no_request(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    at, models, folder, templates = batch_page(monkeypatch, tmp_path, reply(IESCO), reply(LESCO))
    monkeypatch.setattr(
        ui_flow, "load_settings", _raiser(ConfigError("GEMINI_API_KEY", "set your Gemini API key"))
    )
    fill(at, folder, templates)
    at.button(key="generate_csvs").click().run()
    assert "Gemini isn&#x27;t set up correctly" in text(at) and models.calls == []


# ------------------------------------------------------------------ session across navigation


def test_the_bill_and_history_persist_across_every_page_switch(tmp_path: Path) -> None:
    session = done(tmp_path)
    session.history.append(ui_flow.QAItem("Q?", "A.", "model"))
    at = page("decode", session)
    for name in ("results", "batch", "decode"):
        at.session_state["page"] = name
        at.run()
        assert not at.exception and session_of(at) is session
        assert session.result is not None and session.history[0].answer == "A."
    assert "Recent in this session" in text(at)


# ------------------------------------------------------------------ the real upload widget


def uploader_key(at: AppTest) -> str:
    return f"uploader-{session_of(at).uploader_n}"


def test_uploading_a_file_opens_the_review_once_and_a_rerun_does_not_repeat_it() -> None:
    from test_ui_flow import png

    at = page("decode")
    at.file_uploader(key=uploader_key(at)).upload("bill.png", png(), "image/png").run()
    assert not at.exception and session_of(at).upload is not None
    first = session_of(at).upload
    assert "Nothing was masked automatically." in text(at)
    at.run()  # an ordinary rerun keeps the same upload (the file id is already seen)
    assert session_of(at).upload is first
    at.button(key="reset_upload").click().run()  # clears the widget and the upload
    assert session_of(at).upload is None and "Read any electricity bill in" in text(at)


def test_a_non_image_upload_shows_an_error_state_and_no_review() -> None:
    at = page("decode")
    at.file_uploader(key=uploader_key(at)).upload("bill.png", b"not an image", "image/png").run()
    body = text(at)
    assert "The image could not be read" in body and session_of(at).upload is None


# ------------------------------------------------------------------ 09d: samples, steps, paths


def with_samples(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    from test_ui_flow import png

    folder = tmp_path / "samples"
    folder.mkdir()
    for name in ("KESC_0004.png", "LESCO_0005.png", "IESCO_0004.png"):
        (folder / name).write_bytes(png())
    monkeypatch.setattr(ui_flow, "SAMPLE_DIR", folder)
    return folder


def test_the_landing_shows_a_navy_hero_provider_chips_the_10_mb_limit_and_sample_cards(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    with_samples(monkeypatch, tmp_path)
    at = page("decode")
    body = text(at)
    assert "ps-hero" in body and body.count("ps-chip ") >= 3
    assert all(f"ps-chip-{t}" in body for t in ui.TINTS)
    assert "Try a sample bill" in body and body.count("ps-sample-name") == 3
    assert [b.label for b in at.button if b.key and b.key.startswith("sample-")] == [
        "Preview masked bill"
    ] * 3
    assert body.count("Private by design.") == 1  # the single privacy statement, with its expander
    assert "KESC_0004" not in body  # sample file names are never shown


def test_a_sample_opens_the_normal_masked_review_and_never_extracts_unapproved(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    with_samples(monkeypatch, tmp_path)
    at = page("decode")
    key = next(b.key for b in at.button if b.key and b.key.startswith("sample-IESCO"))
    at.button(key=key).click().run()
    assert not at.exception and session_of(at).upload is not None
    assert "Nothing was masked automatically." in text(at)
    assert "extract" not in {b.key for b in at.button}  # explicit approval is still required
    assert not session_of(at).upload.approved  # type: ignore[union-attr]


def test_the_empty_pages_offer_both_actions(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    with_samples(monkeypatch, tmp_path)
    for name, kind in (("results", "results"),):
        at = page(name)
        assert at.button(key=f"empty_sample_{kind}").label == "Try a sample bill"


def test_running_an_extraction_shows_live_steps_then_a_toast(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    use_fake_extraction(monkeypatch, tmp_path, reply(IESCO))
    at = page("decode", approved())
    at.button(key="extract").click().run()
    assert not at.exception and session_of(at).result is not None
    assert [t.proto.body for t in at.toast] == ["Bill decoded"]
    assert session_of(at).notice is None
    at.run()  # the toast is shown once
    assert not at.toast


def test_a_failed_run_is_shown_in_the_danger_style_with_one_reason(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    use_fake_extraction(monkeypatch, tmp_path, client_error())
    at = page("decode", approved())
    at.button(key="extract").click().run()
    body = text(at)
    assert "ps-banner-error" in body and "Couldn&#x27;t read this bill" in body
    assert not at.toast and session_of(at).result is None


def test_no_page_shows_an_absolute_path_or_a_home_directory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import re

    with_samples(monkeypatch, tmp_path)
    seen: list[str] = []
    for name in ("decode", "results", "batch", "privacy"):
        at = page(name)
        seen.append(text(at))
        seen += [str(box.value) for box in at.text_input]
    seen.append(text(page("decode", done(tmp_path))))
    joined = " ".join(seen)
    assert not re.search(r"/Users/|/home/|/var/folders|/private/|\\Users\\", joined)
    assert str(Path.home()) not in joined and str(tmp_path) not in joined


def test_the_batch_page_reports_found_and_reviewed_before_running(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    folder, config = bills_folder(tmp_path, BILLS)
    monkeypatch.setattr(ui_flow, "load_config", lambda: config)
    at = page("batch")
    fill(at, folder, tmp_path)
    body = text(at)
    assert "2 bills found" in body and "ps-chip-blue" in body and "2 reviewed" in body
    assert "ps-chip-teal" in body and "·" not in body.split("2 bills found")[1][:40]
    fill(at, tmp_path / "nothing", tmp_path)
    assert "Folder not found" in text(at)


def test_the_privacy_page_has_one_limits_section_and_no_duplicate_card(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    summary = ui._e(ui.PRIVACY_CARD_SUMMARY)
    decode, privacy = text(page("decode")), text(page("privacy"))
    assert decode.count("Private by design.") == 1 and decode.count(summary) == 1
    assert "Private by design." not in privacy and "<details" not in privacy
    assert "Limits" in privacy and "ps-limits" in privacy
    assert all(ui._e(b) in privacy for b in ui.PRIVACY_CARD_BULLETS)
    assert ui._e(ui.PRIVACY_UPLOAD_WARNING) in privacy
    assert ui.PRIVACY_NOTICE.replace("'", "&#x27;") not in privacy
    assert "Stays on this computer" in privacy and "Sent to Gemini" in privacy


def test_batch_results_tint_the_kpi_tiles_only_when_there_is_something_to_look_at() -> None:
    def outcome(*rows: ui_flow.BatchRow) -> ui_flow.BatchOutcome:
        return ui_flow.BatchOutcome("r", list(rows), [], 0, b"a", b"b", 1, 1, (1, 1), [], "here")

    calm = Session(batch=outcome(ui_flow.BatchRow("A_1", "KE", "ok", "matched", 0, False, "")))
    body = text(page("batch", calm))
    assert "ps-tile-danger" not in body and "ps-tile-warning" not in body
    assert "\N{EN DASH}" in body and "ps-badge-warning" not in body.split("<table")[1]
    busy = Session(
        batch=outcome(
            ui_flow.BatchRow(
                "A_2",
                "KE",
                "provider_mismatch",
                "mismatch",
                1,
                False,
                "",
                flag_checks=(("C4", "Charges add up to total"),),
            ),
            ui_flow.BatchRow("A_3", "Not read", "failed", "n/a", 0, False, "x", "other"),
        )
    )
    body = text(page("batch", busy))
    assert "ps-tile-danger" in body and "ps-tile-warning" in body
    assert "C4 \u00b7 Charges add up to total" in body


def test_batch_results_use_four_columns_status_badges_and_a_cache_line() -> None:
    def row(name: str, status: str, error: str = "", flags: int = 0, **kw: Any) -> ui_flow.BatchRow:
        return ui_flow.BatchRow(name, "KE", status, "matched", flags, kw.get("cache", False), error)

    rows = (
        row("A_1", "ok", cache=True),
        row("A_2", "provider_mismatch", flags=2, cache=True),
        row("A_3", "failed", "x"),
        row("A_4", "failed", "not attempted: an earlier bill stopped the run"),
    )
    outcome = ui_flow.BatchOutcome("r", list(rows), [], 0, b"a", b"b", 4, 4, (4, 4), [], "here")
    at = page("batch", Session(batch=outcome))
    body = text(at)
    head = body[body.index("<thead>") : body.index("</thead>")]
    assert head.count("<th ") == 4 and "Flags" in head and "From cache" not in head
    assert "Provider check" not in head
    assert "2 of 4 from cache" in body and "ps-table-note" in body
    for label, kind in (
        ("Read", "success"),
        ("Provider mismatch", "warning"),
        ("Failed", "danger"),
        ("Not attempted", "neutral"),
    ):
        assert f"ps-badge-{kind}" in body and f"<span>{label}</span>" in body
    assert 'title="' not in body.split("<tbody>")[1].split("2 flags")[0]  # one title, on 2 flags
    assert "2 flags" in body and "ps-chip-blue" in body  # KE chip
    buttons = at.get("download_button")
    assert len(buttons) == 2 and all(b.proto.type == "secondary" for b in buttons)


def test_a_daily_limit_or_a_rejected_key_turns_the_questions_off_until_it_lifts(
    tmp_path: Path,
) -> None:
    session = done(tmp_path)
    exc = ModelError("daily quota")
    exc.kind = "daily_quota"
    ui_flow.fail(session, "ask", exc)
    at = page("results", session)
    assert at.chat_input(key="free_question").disabled
    assert "Available after" in text(at) and "Try again after" in text(at)
    view = ui_flow.failure_for(session, "ask")
    assert view is not None
    session.failures["ask"] = type(view)(**{**view.__dict__, "reset_at": 1.0})  # long ago
    again = page("results", session)
    assert not again.chat_input(key="free_question").disabled  # lifted after the reset
    ui_flow.fail(session, "ask", ConfigError("GEMINI_API_KEY", "x"))
    assert page("results", session).chat_input(key="free_question").disabled


def test_a_batch_that_stopped_on_the_daily_limit_turns_generate_off() -> None:
    row = ui_flow.BatchRow("A_1", "Not read", "failed", "n/a", 0, False, "x", "daily_quota")
    outcome = ui_flow.BatchOutcome("r", [row], [], 1, b"", b"", 0, 0, (1, 1), [], "")
    outcome.finished_at = time.time()
    at = page("batch", Session(batch=outcome))
    assert at.button(key="generate_csvs").disabled and "Available after" in text(at)
    outcome.finished_at = 1.0  # the run ended long before the last reset
    assert not page("batch", Session(batch=outcome)).button(key="generate_csvs").disabled
