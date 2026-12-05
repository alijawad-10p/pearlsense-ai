"""The error catalogue (stage 10b): every cause maps to one title, sentence and next step."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from google.genai import errors as genai_errors
from support import (
    ScriptedModels,
    bills_folder,
    client_error,
    make_extractor,
    quota_error,
    reply,
    server_error,
    settings,
)
from test_app_pages import page, session_of, text, use_fake_extraction
from test_ui_flow import IESCO, approved

import components as ui
import errors
import pipeline
import ui_flow
from config import SOURCE_DIR, ExtractionError, ModelError, PearlSenseError
from extractor import BACKOFF_SECONDS

ATTEMPTS = 1 + len(BACKOFF_SECONDS)
DAY = "GenerateRequestsPerDayPerProjectPerModel-FreeTier"
MINUTE = "GenerateRequestsPerMinutePerProjectPerModel-FreeTier"
KARACHI, LOS_ANGELES = ZoneInfo("Asia/Karachi"), ZoneInfo("America/Los_Angeles")


def auth_error(code: int = 401, message: str = "API key not valid") -> genai_errors.ClientError:
    return genai_errors.ClientError(code, {"error": {"message": message}})


def blocked_reply() -> Any:
    answer = reply("")
    answer.candidates = [SimpleNamespace(finish_reason=SimpleNamespace(name="SAFETY"))]
    return answer


def failure(tmp_path: Path, *script: Any) -> tuple[ui_flow.ErrorView, ScriptedModels, Path]:
    """Run an extraction whose fake model raises ``script``; return the view the page would show."""
    session = approved()
    models = ScriptedModels(*script)
    extractor, log_path = make_extractor(tmp_path, models)
    with pytest.raises(PearlSenseError) as info:
        ui_flow.extract(session, settings_loader=settings, extractor_factory=lambda _s: extractor)
    ui_flow.fail(session, "extract", info.value)
    return session.failures["extract"], models, log_path


# (cause, script, kind, title, action)
CASES: list[tuple[str, list[Any], str, str, str]] = [
    (
        "daily 429",
        [quota_error(DAY)],
        "daily_quota",
        "Today's free Gemini limit is used up",
        "none",
    ),
    (
        "per-minute 429",
        [quota_error(MINUTE, header="30")] * ATTEMPTS,
        "rate_limit",
        "Too many requests",
        "wait_retry",
    ),
    (
        "bare 429",
        [server_error(code=429)] * ATTEMPTS,
        "rate_limit",
        "Too many requests",
        "wait_retry",
    ),
    ("401", [auth_error(401)], "auth", "Gemini isn't set up correctly", "none"),
    ("403", [auth_error(403, "denied")], "auth", "Gemini isn't set up correctly", "none"),
    (
        "bad key (400)",
        [auth_error(400, "API key not valid.")],
        "auth",
        "Gemini isn't set up correctly",
        "none",
    ),
    (
        "connection",
        [ConnectionError("reset")] * ATTEMPTS,
        "network",
        "Can't reach Gemini",
        "retry",
    ),
    ("timeout", [TimeoutError("slow")] * ATTEMPTS, "network", "Can't reach Gemini", "retry"),
    ("503", [server_error()] * ATTEMPTS, "server", "Couldn't read this bill", "retry"),
    ("500", [server_error(code=500)] * ATTEMPTS, "server", "Couldn't read this bill", "retry"),
    ("empty", [reply("")], "empty", "Couldn't read this bill", "retry"),
    ("safety block", [blocked_reply()], "empty", "Couldn't read this bill", "retry"),
    (
        "schema invalid",
        [reply("not json"), reply("still not json")],
        "schema",
        "Couldn't read this bill",
        "retry",
    ),
    ("anything else", [client_error()], "other", "Couldn't read this bill", "retry"),
]


@pytest.mark.parametrize(("cause", "script", "kind", "title", "action"), CASES)
def test_every_cause_maps_to_its_catalogue_entry(
    tmp_path: Path, cause: str, script: list[Any], kind: str, title: str, action: str
) -> None:
    view, _models, _log = failure(tmp_path, *script)
    assert (view.kind_id, view.title, view.action) == (kind, title, action), cause
    assert view.what and view.details
    assert view.kind == "error" and "Traceback" not in view.details


def test_a_daily_limit_is_not_retried_and_a_per_minute_limit_is_bounded(tmp_path: Path) -> None:
    _view, daily, _ = failure(tmp_path / "a", quota_error(DAY))
    assert len(daily.calls) == 1  # no automatic retry on a daily 429
    view, minute, _ = failure(tmp_path / "b", *[quota_error(MINUTE, header="30")] * ATTEMPTS)
    assert len(minute.calls) == ATTEMPTS  # the per-bill call budget stays as it was
    assert view.wait_seconds == 30 and view.what == "Try again in 30s."


def test_a_429_without_quota_details_is_per_minute_and_says_so_in_the_details(
    tmp_path: Path,
) -> None:
    view, _m, _l = failure(tmp_path, *[server_error(code=429)] * ATTEMPTS)
    assert view.kind_id == "rate_limit" and "treated as per-minute" in view.details
    known, _m2, _l2 = failure(tmp_path / "k", *[quota_error(MINUTE)] * ATTEMPTS)
    assert "treated as per-minute" not in known.details and known.wait_seconds == 60


def test_the_retry_delay_of_the_provider_is_used_for_the_wait(tmp_path: Path) -> None:
    view, _m, _l = failure(tmp_path, *[server_error(body_delay="17.2s", code=429)] * ATTEMPTS)
    assert view.wait_seconds == 18  # rounded up


def test_failed_attempts_are_logged_with_the_error_class(tmp_path: Path) -> None:
    _view, _models, log_path = failure(tmp_path, quota_error(DAY))
    records = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()]
    assert records and records[-1]["error_class"] == "ClientError"
    assert records[-1]["model_requested"] == settings().model_name  # the model is on every line


def test_the_daily_text_is_a_title_and_one_sentence_with_the_reset_time() -> None:
    now = datetime(2026, 10, 31, 20, 0, tzinfo=UTC)
    entry = errors.card(ModelError("x"), now, KARACHI)  # kind "other"
    assert entry.kind == "other"
    exc = ModelError("ClientError: daily quota exhausted")
    exc.kind = "daily_quota"
    daily = errors.card(exc, now, KARACHI)
    assert daily.action == "none" and daily.reset_local == "12:00 PM today"
    assert daily.sentence == "Try again after 12:00 PM today. Your bill is saved."
    assert daily.reset_at == datetime(2026, 11, 1, 0, 0, tzinfo=LOS_ANGELES).timestamp()
    assert "MODEL_NAME" not in daily.sentence and ".env" not in daily.sentence


@pytest.mark.parametrize(
    ("now_utc", "zone", "local", "relative"),
    [
        # US daylight time still on: LA midnight (07:00 UTC) is noon in Karachi
        (datetime(2026, 10, 31, 20, 0, tzinfo=UTC), KARACHI, "12:00 PM today", "in 11 h 0 min"),
        # the clocks went back on 1 November: LA midnight is now 08:00 UTC, 1 PM in Karachi
        (datetime(2026, 11, 2, 5, 0, tzinfo=UTC), KARACHI, "1:00 PM today", "in 3 h 0 min"),
        # the 25-hour day itself, in Los Angeles: 00:30 PDT to 00:00 PST is 24 h 30 min
        (
            datetime(2026, 11, 1, 7, 30, tzinfo=UTC),
            LOS_ANGELES,
            "12:00 AM tomorrow",
            "in 24 h 30 min",
        ),
        # the clocks went forward on 8 March: the day is 23 hours long
        (
            datetime(2026, 3, 8, 8, 30, tzinfo=UTC),
            LOS_ANGELES,
            "12:00 AM tomorrow",
            "in 22 h 30 min",
        ),
        (datetime(2026, 3, 9, 20, 0, tzinfo=UTC), KARACHI, "12:00 PM today", "in 11 h 0 min"),
    ],
)
def test_the_reset_is_los_angeles_midnight_in_the_local_zone_across_dst(
    now_utc: datetime, zone: ZoneInfo, local: str, relative: str
) -> None:
    assert errors.format_reset(now_utc, zone) == (local, relative)


def test_the_reset_is_the_next_midnight_even_just_after_midnight() -> None:
    just_after = datetime(2026, 6, 1, 7, 5, tzinfo=UTC)  # 00:05 PDT
    reset = errors.next_quota_reset(just_after)
    assert reset == datetime(2026, 6, 2, 0, 0, tzinfo=LOS_ANGELES)
    local, relative = errors.format_reset(just_after, LOS_ANGELES)
    assert local == "12:00 AM tomorrow" and relative == "in 23 h 55 min"


def test_raw_exception_text_never_reaches_the_callout() -> None:
    exc = ModelError("RAW-SECRET-TEXT from the provider")
    exc.kind = "server"
    entry = errors.card(exc)
    html = ui.error_state(entry.title, entry.sentence)
    assert "RAW-SECRET-TEXT" not in html and "RAW-SECRET-TEXT" in entry.details
    assert errors.scrub(f"{Path.home()}/x/y") == "~/x/y"
    assert "\n" not in html


def test_the_catalogue_copy_is_the_agreed_one_sentence_per_kind() -> None:
    assert set(errors.TITLES) == set(errors.KINDS) and len(errors.KINDS) == 8
    now = datetime(2026, 6, 1, 12, tzinfo=UTC)
    copy = {}
    for kind in errors.KINDS:
        exc = ExtractionError("x") if kind == "schema" else ModelError("x")
        if isinstance(exc, ModelError):
            exc.kind = kind
        entry = errors.card(exc, now, KARACHI)
        assert entry.kind == kind and entry.title == errors.TITLES[kind] and entry.details
        copy[kind] = entry.sentence
    assert copy["auth"] == "Check the API key, then restart the app."
    assert copy["network"] == "Check your connection and try again."
    assert copy["rate_limit"] == "Try again in 60s."
    for kind in ("server", "empty", "schema", "other"):
        assert (
            copy[kind] == "Please try again." and errors.TITLES[kind] == "Couldn't read this bill"
        )
    assert errors.classify(RuntimeError("x")) == "other"
    assert errors.kind_of("nonsense") == "other"


def test_the_batch_summary_names_where_it_stopped_and_what_is_saved() -> None:
    line = errors.batch_summary("daily_quota", 4, 10, "1:00 PM today")
    assert line == "Stopped at 4 of 10. Try again after 1:00 PM today. Finished rows are saved."
    for kind in ("rate_limit", "auth", "network", "server", "other"):
        assert errors.batch_summary(kind, 2, 5).startswith("Stopped at 2 of 5. ")


def test_a_batch_stops_at_the_daily_limit_and_does_not_send_the_other_bills(
    tmp_path: Path,
) -> None:
    folder, config = bills_folder(tmp_path, ("IESCO_0001", "IESCO_0002", "IESCO_0003"))
    models = ScriptedModels(reply(IESCO), quota_error(DAY))
    extractor, _log = make_extractor(tmp_path / "x", models)
    seen: list[int] = []
    results = pipeline.process_folder(
        folder, extractor=extractor, config=config, progress=lambda n, _t, _r: seen.append(n)
    )
    assert [r.status for r in results][1:] == ["failed", "failed"]
    assert [r.error_kind for r in results][1:] == ["daily_quota", "daily_quota"]
    assert "not attempted" in results[2].error and len(models.calls) == 2
    assert seen == [1, 2, 3]  # the page still hears about every row


def test_the_batch_page_shows_one_summary_callout_from_the_catalogue() -> None:
    import app

    rows = [
        ui_flow.BatchRow("IESCO_0001", "IESCO", "ok", "matched", 0, False, ""),
        ui_flow.BatchRow("IESCO_0002", "Not read", "failed", "n/a", 0, False, "x", "daily_quota"),
        ui_flow.BatchRow("IESCO_0003", "Not read", "failed", "n/a", 0, False, "y", "daily_quota"),
    ]
    outcome = ui_flow.BatchOutcome("r", rows, [], 1, b"", b"", 0, 0, (10, 10), [], "")
    html = app._batch_stop(outcome)
    assert html is not None and html.count("ps-banner-error") == 1
    assert "Today&#x27;s free Gemini limit is used up" in html
    assert "Stopped at 2 of 3. Try again after" in html
    assert (
        app._batch_stop(
            ui_flow.BatchOutcome(
                "r",
                [ui_flow.BatchRow("a", "p", "failed", "n/a", 0, False, "z", "")],
                [],
                1,
                b"",
                b"",
                0,
                0,
                (1, 1),
                [],
                "",
            )
        )
        is None
    )


# ------------------------------------------------------------------ the page


def test_one_error_callout_sits_above_the_action_bar_and_the_approval_is_kept(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    use_fake_extraction(monkeypatch, tmp_path, quota_error(DAY))
    at = page("decode", approved())
    at.button(key="extract").click().run()
    body = text(at)
    assert body.count("ps-banner-error") == 1 and "Technical details" not in body
    assert "Today&#x27;s free Gemini limit is used up" in body
    assert "Try again after" in body and "Your bill is saved." in body
    assert at.button(key="extract").disabled and "Available after" in body  # locked, with why
    assert "Could not read the bill" not in body  # no second status line
    assert not [b for b in at.button if b.key and b.key.startswith("retry")]  # no retry on daily
    upload = session_of(at).upload
    assert upload is not None and upload.approved and session_of(at).result is None
    assert at.button(key="extract").proto.type == "primary"  # the bar is unchanged
    values = [m.value for m in at.markdown]
    error_at = next(i for i, v in enumerate(values) if "ps-banner-error" in v)
    assert not any("ps-banner-error" in v for v in values[:error_at])
    assert "Masked areas" in " ".join(values[:error_at])  # after the cards, before the bar


def test_a_server_error_offers_try_again_and_the_retry_runs_without_new_approval(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    use_fake_extraction(monkeypatch, tmp_path, *[server_error()] * ATTEMPTS, reply(IESCO))
    at = page("decode", approved())
    at.button(key="extract").click().run()
    assert "Couldn&#x27;t read this bill" in text(at) and session_of(at).result is None
    at.button(key="retry_extract").click().run()
    assert not at.exception and session_of(at).result is not None
    assert session_of(at).retry is None


def test_a_per_minute_limit_shows_a_disabled_countdown_until_the_delay_passes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    use_fake_extraction(monkeypatch, tmp_path, *[quota_error(MINUTE, header="45")] * ATTEMPTS)
    at = page("decode", approved())
    at.button(key="extract").click().run()
    waiting = at.button(key="retry_wait_extract")
    assert waiting.disabled and re.fullmatch(r"Try again in \d+s", waiting.label)
    view = ui_flow.failure_for(session_of(at), "extract")
    assert view is not None
    session_of(at).failures["extract"] = type(view)(
        **{**view.__dict__, "failed_at": view.failed_at - 60}
    )
    at.run()
    assert at.button(key="retry_extract").label == "Try again"  # the delay has passed


def test_an_invalid_key_asks_for_the_key_and_has_no_retry_button(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    use_fake_extraction(monkeypatch, tmp_path, auth_error())
    at = page("decode", approved())
    at.button(key="extract").click().run()
    body = text(at)
    assert "Gemini isn&#x27;t set up correctly" in body and "GEMINI_API_KEY" not in body
    assert not [b for b in at.button if b.key and b.key.startswith("retry")]


def test_the_ask_page_uses_the_same_catalogue_and_retries_the_last_question(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from test_ui_flow import done

    session = done(tmp_path)
    calls: list[str] = []

    def flaky(_session: Any, question: str) -> None:
        ui_flow.clear_failures(_session, "ask")
        calls.append(question)
        if len(calls) == 1:
            exc = ModelError("busy")
            exc.kind = "server"
            raise exc

    monkeypatch.setattr(ui_flow, "ask", flaky)
    at = page("results", session)
    at.chat_input(key="free_question").set_value("How much?").run()
    assert "Couldn&#x27;t read this bill" in text(at) and calls == ["How much?"]
    at.button(key="retry_ask").click().run()
    assert calls == ["How much?", "How much?"] and "Couldn&#x27;t read this bill" not in text(at)


# ------------------------------------------------------------------ icons and the model


def test_the_system_font_rule_does_not_target_icon_elements() -> None:
    css = (SOURCE_DIR / "assets" / "styles.css").read_text(encoding="utf-8")
    rule = next(
        line
        for line in css.splitlines()
        if "font-family" not in line and ":not(" in line and '[data-testid="stApp"] :is(' in line
    )
    for selector in (
        '[data-testid="stIconMaterial"]',
        '[data-testid^="stExpanderIcon"]',
        '[class*="material-symbols"]',
        '[translate="no"]',
        ".ps-icon",
    ):
        assert selector in rule, selector
    assert "font-family: var(--ps-font)" in css


def test_the_status_pill_shows_the_configured_model_shortened() -> None:
    def loader(name: str) -> Any:
        return lambda **_k: SimpleNamespace(model_name=name)

    assert ui_flow.model_label(loader("gemini-3.5-flash-lite")) == "gemini-3.5-flash-lite"
    long = ui_flow.model_label(loader("gemini-3.5-flash-preview-experimental-0001"))
    assert len(long) == ui_flow.MODEL_LABEL_CHARS and long.endswith("…")
    assert ui_flow.model_label(loader("<your-model>")) == ""

    def broken(**_k: object) -> Any:
        raise RuntimeError("no settings")

    assert ui_flow.model_label(broken) == ""


def test_the_pill_reads_gemini_model_tier_and_masking(monkeypatch: pytest.MonkeyPatch) -> None:
    import app
    import redaction

    monkeypatch.setattr(ui_flow, "model_label", lambda: "gemini-3.5-flash-lite")
    monkeypatch.setattr(redaction, "load_config", lambda: SimpleNamespace(counts=lambda: (3, 0)))
    assert app.status_pill() == ("Gemini gemini-3.5-flash-lite · free tier · masking on", "success")


def test_the_model_comes_from_model_name_and_is_part_of_every_cache_key() -> None:
    from config import load_settings

    env = {"MODEL_NAME": "gemini-3.5-flash-lite", "GEMINI_API_KEY": "AIza" + "k" * 35}
    assert load_settings(env).model_name == "gemini-3.5-flash-lite"
    assert "GEMINI_MODEL" not in (SOURCE_DIR / "config.py").read_text(encoding="utf-8")
    from cache import cache_key

    base: dict[str, Any] = {
        "masked_image_sha256": "a",
        "original_sha256": "b",
        "redaction_entry_sha256": "c",
        "preprocess_version": "1",
        "max_side": 3072,
        "prompt_sha256": "d",
        "response_schema_sha256": "e",
    }
    assert cache_key(model="model-a", **base) != cache_key(model="model-b", **base)
