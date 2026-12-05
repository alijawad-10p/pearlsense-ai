"""App shell smoke tests (SPEC §18.5, stage 9a): destinations, empty states, no model call."""

from __future__ import annotations

import pytest
from streamlit.testing.v1 import AppTest

import components as ui
import redaction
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


def test_the_default_destination_is_the_dashboard_empty_state_with_the_stepper() -> None:
    text = body(shell())
    assert "No bill yet" in text and "ps-stepper" in text and ">Dashboard<" in text


@pytest.mark.parametrize(
    ("name", "title", "empty"),
    [
        ("dashboard", "Dashboard", "No bill yet"),
        ("bill_details", "Bill details", "No bill loaded"),
        ("ask", "Ask about this bill", "No bill loaded"),
        ("batch", "Batch results", "No batch run yet"),
    ],
)
def test_each_destination_renders_its_title_and_empty_state(
    name: str, title: str, empty: str
) -> None:
    at = page(name)
    assert not at.exception
    text = body(at)
    assert f">{title}<" in text and empty in text


def test_the_sidebar_carries_the_compact_privacy_notice_with_learn_more() -> None:
    side = " ".join(m.value for m in shell().sidebar.markdown)
    assert "Learn more" in side and ui.PRIVACY_COMPACT in side


def test_chips_report_model_redaction_and_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    import app

    monkeypatch.setenv("MODEL_NAME", "some-model")
    monkeypatch.setattr(redaction, "load_config", lambda: _Config(3, 0))
    chips = app.status_chips()
    assert chips == [
        ("Model: some-model", "info"),
        ("Redaction: all reviewed", "success"),
        ("Cache: on", "neutral"),
    ]
    monkeypatch.delenv("MODEL_NAME")
    monkeypatch.setattr(redaction, "load_config", lambda: _Config(1, 2))
    assert app.status_chips()[:2] == [
        ("Model: not configured", "warning"),
        ("Redaction: 2 pending", "warning"),
    ]


def test_an_unreadable_redaction_registry_fails_closed_in_the_chips(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import app

    def broken() -> object:
        raise RedactionError("broken")

    monkeypatch.setattr(redaction, "load_config", broken)
    assert ("Redaction: unavailable", "danger") in app.status_chips()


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
    for name in ("dashboard", "bill_details", "ask", "batch"):
        assert not page(name).exception
    assert not shell().exception


class _Config:
    def __init__(self, reviewed: int, pending: int) -> None:
        self._counts = (reviewed, pending)

    def counts(self) -> tuple[int, int]:
        return self._counts
