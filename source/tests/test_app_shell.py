"""App shell smoke tests (SPEC §18.5, stage 9a): destinations, empty states, no model call."""

from __future__ import annotations

import pytest
from streamlit.testing.v1 import AppTest

import components as ui
import redaction
import ui_flow
from config import SOURCE_DIR, RedactionError

APP = str(SOURCE_DIR / "app.py")


def shell() -> AppTest:
    at = AppTest.from_file(APP, default_timeout=30)
    at.run()
    return at


def page(name: str) -> AppTest:
    at = AppTest.from_string(f"import app\napp.{name}()", default_timeout=30)
    at.run()
    return at


def body(at: AppTest) -> str:
    return " ".join(m.value for m in at.markdown)


def test_the_app_starts_and_emits_the_header_and_one_stylesheet() -> None:
    at = shell()
    assert not at.exception
    text = body(at)
    assert "PearlSense AI" in text and "ps-header" in text
    assert text.count("<style>") == 1 and "--ps-size-16" in text


def test_the_default_destination_is_the_landing_with_a_hero_three_steps_and_the_upload() -> None:
    at = shell()
    text = body(at)
    assert "Read any electricity bill in" in text and 'ps-hero-accent">seconds' in text
    assert 'href="#ps-upload"' in text and 'href="#ps-samples"' in text and "ps-hero" in text
    assert "Private by design." in text and text.count("ps-card ps-preview") == 4
    assert '<ol class="ps-stepper"' not in text  # the rail appears once a bill is under review
    assert len(list(at.get("file_uploader"))) == 1


@pytest.mark.parametrize(
    ("name", "title", "empty"),
    [
        ("decode", "Read any electricity bill in", "Private by design."),
        ("results", "Results", "No bill loaded"),
        ("batch", "Batch", "No batch run yet"),
    ],
)
def test_each_destination_renders_its_title_and_empty_state(
    name: str, title: str, empty: str
) -> None:
    at = page(name)
    assert not at.exception
    text = body(at)
    assert title in text and empty in text


def test_the_sidebar_has_the_wordmark_and_no_long_privacy_paragraph() -> None:
    side = " ".join(m.value for m in shell().sidebar.markdown)
    assert "ps-brand" not in side and "Masking on" in side and "ps-dot-col" in side
    assert (SOURCE_DIR / "assets" / "logo.svg").read_text(encoding="utf-8").count("PearlSense AI")
    assert ui.PRIVACY_NOTICE not in side and "Learn more" not in side


def test_the_privacy_page_is_one_help_destination_with_the_full_notice() -> None:
    assert ui.PRIVACY_PAGE_TITLE == "Privacy & how it works"
    text = body(page("privacy"))
    assert "Privacy &amp; how it works" in text or ui.PRIVACY_PAGE_TITLE in text
    assert "Don&#x27;t upload" in text and text.count('class="ps-how-item"') == 3


def test_one_pill_reports_model_tier_and_masking(monkeypatch: pytest.MonkeyPatch) -> None:
    import app

    monkeypatch.setattr(ui_flow, "model_label", lambda: "")
    monkeypatch.setattr(redaction, "load_config", lambda: _Config(3, 0))
    assert app.status_pill() == ("Gemini · free tier · masking on", "success")
    monkeypatch.setattr(redaction, "load_config", lambda: _Config(1, 2))
    label, kind = app.status_pill()
    assert kind == "warning" and "2 pending review" in label
    monkeypatch.setattr(redaction, "load_config", lambda: _Config(0, 0))
    assert app.status_pill()[1] == "warning"  # nothing reviewed is not "masking on"


def test_an_unreadable_redaction_registry_fails_closed_in_the_pill(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import app

    def broken() -> object:
        raise RedactionError("broken")

    monkeypatch.setattr(redaction, "load_config", broken)
    label, kind = app.status_pill()
    assert kind == "danger" and "masking unavailable" in label


def test_starting_and_navigating_never_touch_the_model_cache_or_an_image(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import extractor
    import imaging
    import pipeline

    def boom(*_a: object, **_k: object) -> None:
        raise AssertionError("the shell must not extract, load an image or call a model")

    monkeypatch.setattr(pipeline, "process_bill", boom)
    monkeypatch.setattr(pipeline, "process_folder", boom)
    monkeypatch.setattr(imaging, "load_image", boom)
    monkeypatch.setattr(extractor.Extractor, "extract", boom)
    for name in ("decode", "results", "batch", "privacy"):
        assert not page(name).exception
    assert not shell().exception


class _Config:
    def __init__(self, reviewed: int, pending: int) -> None:
        self._counts = (reviewed, pending)

    def counts(self) -> tuple[int, int]:
        return self._counts


def test_the_navigation_has_three_pages_and_old_addresses_redirect_to_results() -> None:
    import app

    at = AppTest.from_string("import app\napp.main()", default_timeout=30)
    at.run()
    assert not at.exception
    pages = app._PAGES
    assert [pages[k].title for k in ("decode", "results", "batch")] == [
        "Decode a bill",
        "Results",
        "Batch",
    ]
    assert not hasattr(app, "ask") and not hasattr(app, "bill_details")  # no separate pages
    assert (pages["ask"].url_path, pages["details"].url_path) == ("ask", "bill-details")
    assert pages["decode"]._default and pages["privacy"].url_path == "privacy"
    assert getattr(pages["ask"], "_visibility", "hidden") == "hidden"
    assert getattr(pages["details"], "_visibility", "hidden") == "hidden"
    assert getattr(pages["privacy"], "_visibility", "hidden") == "hidden"


def test_the_app_stops_at_startup_on_a_model_outside_the_allowlist(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MODEL_NAME", "gemini-9-flash")
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setattr("config.ENV_FILE", SOURCE_DIR / "no-such.env")  # never the real .env
    at = AppTest.from_string("import app\napp.main()", default_timeout=30)
    at.run()
    text = body(at)
    assert not at.exception and "Configuration problem" in text
    assert "not an allowed model" in text and "gemini-3.5-flash-lite" in text
    assert "Decode a bill" not in text  # nothing else is drawn
