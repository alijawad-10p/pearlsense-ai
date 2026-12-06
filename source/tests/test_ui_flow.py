"""ui_flow tests (SPEC §15, stage 9b): session, upload, approval, extraction, Q&A, batch.

Synthetic images and fake extractors/clients only. Settings loading and detection are patched by
an autouse fixture, so no test can read ``.env``, run OCR or reach a model unless it says so.
"""

from __future__ import annotations

import hashlib
import io
import json
import tempfile
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any, get_args

import pytest
from factories import make_bill
from PIL import Image
from support import ScriptedModels, bills_folder, client_error, make_extractor, reply, settings
from test_exporter import QUESTIONS, rows, write_templates
from test_freeform import FakeModels, client, ok, records

import exporter
import pii_detect
import redaction
import ui_flow
from answers import MAX_QUESTION_CHARS
from config import (
    LLM_LOG_PATH,
    REPO_ROOT,
    ConfigError,
    ImageError,
    ModelError,
    RedactionError,
    TemplateError,
)
from extractor import Extractor
from pipeline import BillResult
from redaction import Entry, RedactionConfig, Region
from ui_flow import ApprovalRequired, Session, UiInputError

IESCO = make_bill(provider="IESCO", units_consumed="120", current_bill="2500").model_dump_json()
LESCO = make_bill(provider="LESCO").model_dump_json()
SECRET_TARIFF = "SECRET-T"


@pytest.fixture(autouse=True)
def no_real_settings_or_ocr(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*_a: object, **_k: object) -> None:
        raise AssertionError("settings, the registry or a model must not be reached here")

    monkeypatch.setattr(ui_flow, "load_settings", boom)
    monkeypatch.setattr(ui_flow, "load_config", boom)
    monkeypatch.setattr(pii_detect, "detect_image", lambda _image: [])


def png(shade: int = 200) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (80, 60), (shade, 160, 100)).save(buffer, format="PNG")
    return buffer.getvalue()


def leftovers() -> set[str]:
    return {p.name for p in Path(tempfile.gettempdir()).glob("pearlsense-*")}


def opened() -> Session:
    session = Session()
    ui_flow.start_upload(session, png(), "bill.png")
    return session


def approved() -> Session:
    session = opened()
    ui_flow.approve(session)
    return session


def recorder(calls: list[Any]) -> Any:
    """A factory that records its argument and returns None (a test passes it only to prove
    that it is never called)."""

    def record(value: Any) -> Any:
        calls.append(value)

    return record


class Counter:
    """A settings loader that counts calls (and returns the fake settings)."""

    def __init__(self, error: Exception | None = None) -> None:
        self.calls, self.error = 0, error

    def __call__(self) -> Any:
        self.calls += 1
        if self.error:
            raise self.error
        return settings()


def extraction_for(tmp_path: Path, *script: Any) -> tuple[Any, ScriptedModels, list[Any]]:
    models = ScriptedModels(*script)
    extractor, _ = make_extractor(tmp_path, models)
    built: list[Any] = []

    def factory(s: Any) -> Extractor:
        built.append(s)
        return extractor

    return factory, models, built


def done(tmp_path: Path, payload: str = IESCO) -> Session:
    session = approved()
    factory, _models, _built = extraction_for(tmp_path, reply(payload))
    ui_flow.extract(session, settings_loader=settings, extractor_factory=factory)
    return session


# ------------------------------------------------------------------ session


def test_the_session_is_created_once_and_persists_in_the_store() -> None:
    store: dict[str, Any] = {}
    first = ui_flow.get_session(store)
    first.recent.append("Bill 1")
    assert ui_flow.get_session(store) is first and first.recent == ["Bill 1"]
    store[ui_flow.SESSION_KEY] = "not a session"
    assert isinstance(ui_flow.get_session(store), Session)


def test_a_finished_bill_stays_in_the_session_across_page_switches(tmp_path: Path) -> None:
    store: dict[str, Any] = {}
    ses = ui_flow.get_session(store)
    ses.upload = opened().upload
    ui_flow.approve(ses)
    factory, models, _ = extraction_for(tmp_path, reply(IESCO))
    result = ui_flow.extract(ses, settings_loader=settings, extractor_factory=factory)
    for _page in ("results", "batch", "decode"):  # navigation reads, never extracts
        again = ui_flow.get_session(store)
        assert again.result is result and ui_flow.level1_json(again.result)
    assert len(models.calls) == 1


# ------------------------------------------------------------------ upload lifecycle


def test_an_upload_is_decoded_proposed_and_leaves_no_temporary_file() -> None:
    before = leftovers()
    session = opened()
    upload = session.upload
    assert upload is not None and not upload.approved and upload.entry.regions == []
    assert upload.bill_id.startswith("UPLOAD_") and len(upload.bill_id) == 23
    assert upload.sha256 == hashlib.sha256(png()).hexdigest()
    assert leftovers() == before
    assert upload.bill_id not in repr(session)  # never displayed through the repr either


def _known_registry(monkeypatch: pytest.MonkeyPatch, size: tuple[int, int] = (80, 60)) -> Region:
    region = Region(box=(5, 5, 30, 20), reason="other")
    entry = Entry(
        original_sha256=hashlib.sha256(png()).hexdigest(),
        width=size[0],
        height=size[1],
        reviewed=True,
        reviewed_by=redaction.APPROVER,
        reviewed_on=date.today().isoformat(),
        reviewed_regions_sha256=redaction.region_set_sha256([region], []),
        regions=[region],
    )
    config = RedactionConfig.model_validate({"KNOWN_0001": entry})
    monkeypatch.setattr(redaction, "load_config", lambda: config)
    return region


def test_a_known_image_opens_with_its_approved_regions_but_needs_a_fresh_approval(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    region = _known_registry(monkeypatch)
    monkeypatch.setattr(
        pii_detect, "detect_image", lambda _i: pytest.fail("detection must not run here")
    )
    session = opened()
    upload = session.upload
    assert upload is not None and upload.entry.regions == [region]
    assert not upload.approved and not ui_flow.can_extract(session)
    ui_flow.approve(session)
    assert ui_flow.can_extract(session)
    ui_flow.add_region(session, (40, 30, 60, 50), "other")  # changing regions withdraws it
    assert not ui_flow.can_extract(session) and len(session.upload.entry.regions) == 2  # type: ignore[union-attr]


def test_an_image_with_a_different_size_or_hash_keeps_local_detection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _known_registry(monkeypatch, size=(81, 60))
    session = opened()  # same hash, different recorded size: not the same image
    assert session.upload is not None and session.upload.entry.regions == []
    _known_registry(monkeypatch)
    other = Session()
    ui_flow.start_upload(other, png(150), "other.png")  # unknown hash
    assert other.upload is not None and other.upload.entry.regions == []


def test_only_png_and_jpeg_are_accepted_and_a_corrupt_file_is_refused() -> None:
    session, before = Session(), leftovers()
    with pytest.raises(ImageError):
        ui_flow.start_upload(session, b"%PDF-1.4", "bill.pdf")
    with pytest.raises(ImageError):
        ui_flow.start_upload(session, b"not an image", "bill.png")
    assert session.upload is None and leftovers() == before


def test_each_upload_gets_its_own_internal_id_and_replaces_the_previous_one() -> None:
    session = opened()
    first = session.upload
    ui_flow.start_upload(session, png(150), "other.jpg")
    assert session.upload is not first and session.upload is not None and first is not None
    assert session.upload.bill_id != first.bill_id and not session.upload.approved


def test_a_detection_failure_blocks_with_no_fallback_and_no_settings_load() -> None:
    def broken(_i: object, _s: object, _e: object = None) -> None:
        raise RedactionError("text recognition is not available")

    session = Session()
    loader = Counter()
    original = redaction.propose
    redaction.propose = broken  # type: ignore[assignment]
    try:
        with pytest.raises(RedactionError):
            ui_flow.start_upload(session, png(), "bill.png")
    finally:
        redaction.propose = original
    assert session.upload is None and session.blocked == "text recognition is not available"
    assert ui_flow.stepper_states(session) == {"Decode": "done", "Redact": "failed"}
    assert not ui_flow.can_extract(session)
    with pytest.raises(ApprovalRequired):
        ui_flow.extract(session, settings_loader=loader)
    assert loader.calls == 0


def test_reset_clears_the_upload_and_the_file_widget() -> None:
    session = opened()
    widget = session.uploader_n
    ui_flow.reset_upload(session)
    assert session.upload is None and session.uploader_n == widget + 1 and session.seen_file is None


# ------------------------------------------------------------------ approval and withdrawal


def test_zero_detected_regions_still_need_explicit_approval() -> None:
    session = opened()
    assert session.upload is not None and session.upload.entry.regions == []
    assert not ui_flow.can_extract(session)
    ui_flow.approve(session)
    assert ui_flow.can_extract(session) and session.upload.entry.reviewed_by == "session user"


def test_any_region_change_withdraws_approval_and_the_new_set_needs_approval() -> None:
    session = approved()
    ui_flow.add_region(session, (2, 2, 20, 12), "person_name")
    assert session.upload is not None and not session.upload.approved
    assert not ui_flow.can_extract(session)
    ui_flow.approve(session)
    assert ui_flow.can_extract(session) and len(session.upload.entry.regions) == 1
    ui_flow.remove_region(session, 0)
    assert not ui_flow.can_extract(session) and session.upload.entry.regions == []
    ui_flow.approve(session)
    assert ui_flow.can_extract(session)


def test_a_bad_region_is_refused_and_leaves_the_state_as_it_was() -> None:
    session = approved()
    for box in ((10, 10, 10, 20), (0, 0, 500, 500), (20, 20, 5, 5)):
        with pytest.raises(UiInputError):
            ui_flow.add_region(session, box, "person_name")
    assert ui_flow.can_extract(session)  # nothing changed, so approval stands
    with pytest.raises(RedactionError):
        ui_flow.remove_region(session, 3)


def test_the_approval_covers_exactly_the_previewed_regions() -> None:
    session = opened()
    ui_flow.add_region(session, (2, 2, 20, 12), "person_name")
    assert session.upload is not None
    shown = ui_flow.current_preview(session.upload)
    assert shown.mask_count == 1
    ui_flow.add_region(session, (30, 30, 50, 40), "gps")  # the set changed after the preview
    with pytest.raises(RedactionError):
        redaction.approve_session(session.upload.entry, shown)


def test_session_approval_never_reaches_the_registry(tmp_path: Path) -> None:
    session = approved()
    assert session.upload is not None
    config = redaction.RedactionConfig.model_validate(
        {session.upload.bill_id: session.upload.entry}
    )
    with pytest.raises(RedactionError):
        redaction.save_config(config, tmp_path / "redaction.json")
    assert not (tmp_path / "redaction.json").exists()


def test_the_review_stepper_follows_the_state() -> None:
    session = opened()
    assert ui_flow.stepper_states(session) == {
        "Decode": "done",
        "Redact": "done",
        "Review": "active",
    }
    ui_flow.approve(session)
    assert ui_flow.stepper_states(session) == {"Decode": "done", "Redact": "done", "Review": "done"}
    assert ui_flow.stepper_states(Session()) == {}


# ------------------------------------------------------------------ extraction gating


def test_extract_without_approval_stops_before_settings_or_a_model() -> None:
    loader = Counter()
    factory_calls: list[Any] = []
    session = opened()
    with pytest.raises(ApprovalRequired):
        ui_flow.extract(session, settings_loader=loader, extractor_factory=recorder(factory_calls))
    with pytest.raises(ApprovalRequired):
        ui_flow.extract(Session(), settings_loader=loader)
    assert loader.calls == 0 and factory_calls == [] and session.result is None


def test_a_withdrawn_approval_blocks_extraction_again() -> None:
    session = approved()
    ui_flow.add_region(session, (2, 2, 20, 12), "person_name")
    loader = Counter()
    with pytest.raises(ApprovalRequired):
        ui_flow.extract(session, settings_loader=loader)
    assert loader.calls == 0


def test_a_missing_configuration_fails_before_any_request_and_keeps_the_upload() -> None:
    session = approved()
    loader = Counter(ConfigError("GEMINI_API_KEY", "set your Gemini API key in source/.env"))
    built: list[Any] = []
    with pytest.raises(ConfigError):
        ui_flow.extract(session, settings_loader=loader, extractor_factory=recorder(built))
    assert loader.calls == 1 and built == [] and session.result is None
    assert ui_flow.can_extract(session) and session.model_name is None
    view = ui_flow.error_view(ConfigError("GEMINI_API_KEY", "set your Gemini API key"))
    assert view.title == "Gemini isn't set up correctly" and view.kind_id == "auth"
    assert (
        view.what == "Check the API key, then restart the app." and "GEMINI_API_KEY" in view.details
    )


def test_a_successful_extraction_keeps_the_result_and_drops_the_upload(tmp_path: Path) -> None:
    before = leftovers()
    session = approved()
    factory, models, built = extraction_for(tmp_path, reply(IESCO))
    result = ui_flow.extract(session, settings_loader=settings, extractor_factory=factory)
    assert isinstance(result, BillResult) and session.result is result
    assert result.status == "ok" and result.provider_status == "not_cross_checked"
    assert session.upload is None and session.model_name == "model-x" and len(built) == 1
    assert session.uploader_n == 1 and session.seen_file is None  # the widget is cleared
    assert len(models.calls) == 1 and leftovers() == before
    assert session.recent == ["Bill 1: IESCO, 2026-09"] and "UPLOAD_" not in session.recent[0]
    assert ui_flow.stepper_states(session)["Answer"] == "done"
    assert session.history == []


def test_a_failed_extraction_cleans_up_and_allows_a_retry(tmp_path: Path) -> None:
    before = leftovers()
    session = approved()
    factory, _models, _ = extraction_for(tmp_path, client_error())
    with pytest.raises(ModelError):
        ui_flow.extract(session, settings_loader=settings, extractor_factory=factory)
    assert leftovers() == before and session.result is None
    assert session.upload is not None and ui_flow.can_extract(session)  # retry needs no re-approval
    again, _models2, _ = extraction_for(tmp_path / "retry", reply(IESCO))
    ui_flow.extract(session, settings_loader=settings, extractor_factory=again)
    assert session.result is not None and session.upload is None


def test_errors_map_to_plain_states_without_stack_traces() -> None:
    cases = [
        (RedactionError("gate"), "blocked", "Blocked: the image cannot be sent"),
        (ImageError("bad"), "error", "The image could not be read"),
        (ModelError("a model problem"), "error", "Couldn't read this bill"),
        (TemplateError("x"), "error", "The batch inputs are not valid"),
        (UiInputError("x"), "warning", "That input cannot be used"),
        (RuntimeError("secret detail"), "error", "Couldn't read this bill"),
    ]
    for exc, kind, title in cases:
        view = ui_flow.error_view(exc)
        assert (view.kind, view.title) == (kind, title)
        assert "Traceback" not in view.what + view.details and view.what
    assert "secret detail" not in ui_flow.error_view(RuntimeError("secret detail")).what


# ------------------------------------------------------------------ Ask about this bill


def test_standard_answers_come_from_the_result_and_mark_estimates(tmp_path: Path) -> None:
    session = done(tmp_path)
    assert session.result is not None
    texts = ui_flow.question_texts()
    assert list(texts) == [f"Q{n}" for n in range(1, 13)]
    item = ui_flow.standard_answer(session, "Q1", texts["Q1"])
    assert item.answer == session.result.answers["Q1"] and item.source == "calculated"
    assert ui_flow.looks_like_estimate("Estimate: about 5") and not ui_flow.looks_like_estimate(
        "No"
    )
    with pytest.raises(UiInputError):
        ui_flow.standard_answer(Session(), "Q1", "q")


def test_question_input_boundaries() -> None:
    assert ui_flow.validate_question("  hello  ") == "hello"
    assert len(ui_flow.validate_question("x" * MAX_QUESTION_CHARS)) == MAX_QUESTION_CHARS
    for bad in ("", "   ", "\n\t", "x" * (MAX_QUESTION_CHARS + 1)):
        with pytest.raises(UiInputError):
            ui_flow.validate_question(bad)


def test_a_free_form_question_uses_validated_data_only_and_is_recorded(tmp_path: Path) -> None:
    session = done(tmp_path)
    models = FakeModels(ok("The bill is PKR 2,500."))
    sdk_client, _log = client(tmp_path, models)
    loader = Counter()
    answer = ui_flow.ask(
        session, " What is my bill? ", settings_loader=loader, client_factory=lambda _s: sdk_client
    )
    assert answer.text == "The bill is PKR 2,500." and loader.calls == 1
    assert [(q.question, q.answer, q.source) for q in session.history] == [
        ("What is my bill?", "The bill is PKR 2,500.", "model")
    ]
    contents = models.calls[0]["contents"]
    parts = contents if isinstance(contents, list) else [contents]
    assert all(isinstance(part, str) for part in parts)  # text only: no image part
    assert "What is my bill?" in "".join(parts)


def test_a_free_form_question_with_bad_input_or_no_bill_never_loads_settings(
    tmp_path: Path,
) -> None:
    loader = Counter()
    session = done(tmp_path)
    for bad in ("", "x" * (MAX_QUESTION_CHARS + 1)):
        with pytest.raises(UiInputError):
            ui_flow.ask(session, bad, settings_loader=loader)
    with pytest.raises(UiInputError):
        ui_flow.ask(Session(), "hello", settings_loader=loader)
    assert loader.calls == 0 and session.history == []


def test_a_free_form_configuration_error_makes_no_client_and_no_request(tmp_path: Path) -> None:
    session = done(tmp_path)
    built: list[Any] = []
    loader = Counter(ConfigError("GEMINI_API_KEY", "missing"))
    with pytest.raises(ConfigError):
        ui_flow.ask(session, "hello", settings_loader=loader, client_factory=recorder(built))
    assert built == [] and session.history == []


def test_a_free_form_model_error_is_raised_and_not_recorded(tmp_path: Path) -> None:
    session = done(tmp_path)
    models = FakeModels(client_error())
    sdk_client, _ = client(tmp_path, models)
    with pytest.raises(ModelError):
        ui_flow.ask(
            session, "hello", settings_loader=settings, client_factory=lambda _s: sdk_client
        )
    assert session.history == []


def test_the_level1_json_and_answers_match_the_exported_csv_rows(tmp_path: Path) -> None:
    session = done(tmp_path)
    result = session.result
    assert result is not None
    templates_dir = write_templates(tmp_path / "t", ["IESCO_0001"])
    out1, out2 = tmp_path / "l1.csv", tmp_path / "l2.csv"
    exporter.write_files(exporter.read_templates(templates_dir), {"IESCO_0001": result}, out1, out2)
    assert rows(out1)[1][1] == ui_flow.level1_json(result)
    level2 = {r[1]: r[3] for r in rows(out2)[1:]}
    assert level2 == {q: result.answers[q] for q in QUESTIONS}


# ------------------------------------------------------------------ batch

BILLS = ("IESCO_0001", "LESCO_0002")


def batch_setup(tmp_path: Path, *script: Any) -> dict[str, Any]:
    folder, config = bills_folder(tmp_path, BILLS)
    templates = write_templates(tmp_path / "templates", list(BILLS))
    factory, models, _ = extraction_for(tmp_path, *script)
    return {
        "bills": str(folder),
        "templates": str(templates),
        "models": models,
        "kwargs": {
            "settings_loader": settings,
            "extractor_factory": factory,
            "config_loader": lambda: config,
            "required": (2, 24),
            "error_log": tmp_path / "errors.log",
        },
    }


def output_state() -> dict[str, str]:
    out = REPO_ROOT / "output"
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.glob("*"))}


def test_a_batch_verifies_both_files_and_offers_bytes_without_touching_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    setup = batch_setup(tmp_path, reply(IESCO), reply(LESCO))
    before, tmp_before = output_state(), leftovers()
    published: list[Path] = []
    real = exporter.publish_outputs

    def spy(templates: Any, results: Any, out_dir: Path, **kw: Any) -> list[str]:
        published.append(out_dir)
        return real(templates, results, out_dir, **kw)

    def no_retire(_out: Path) -> None:
        raise AssertionError("the UI must never retire the committed outputs")

    monkeypatch.setattr(exporter, "publish_outputs", spy)
    monkeypatch.setattr(exporter, "retire_stale", no_retire)
    seen: list[tuple[int, int, str]] = []

    def on_progress(n: int, total: int, result: BillResult) -> None:
        seen.append((n, total, result.status))

    session = Session()
    outcome = ui_flow.run_batch(
        session, setup["bills"], setup["templates"], progress=on_progress,
        **setup["kwargs"],
    )  # fmt: skip
    assert outcome.problems == [] and outcome.exit_code == 0 and ui_flow.csv_rows_exact(outcome)
    assert (outcome.level1_rows, outcome.level2_rows) == (2, 24)
    assert seen == [(1, 2, "ok"), (2, 2, "ok")]
    assert outcome.level1.decode().splitlines()[0] == "bill_id,json"
    assert outcome.level2.decode().splitlines()[0] == "bill_id,question_id,question,answer"
    assert [r.bill_id for r in outcome.rows] == list(BILLS) and session.batch is outcome
    assert published and REPO_ROOT not in published[0].parents and not published[0].exists()
    assert output_state() == before and leftovers() == tmp_before


def test_a_provider_mismatch_is_listed_for_review_and_exits_two(tmp_path: Path) -> None:
    setup = batch_setup(tmp_path, reply(LESCO), reply(LESCO), reply(LESCO))
    outcome = ui_flow.run_batch(Session(), setup["bills"], setup["templates"], **setup["kwargs"])
    assert outcome.exit_code == 2 and outcome.review == ["IESCO_0001"]
    assert outcome.problems == [] and outcome.level1


def test_a_failed_bill_is_reported_and_the_batch_continues(tmp_path: Path) -> None:
    setup = batch_setup(tmp_path, client_error(), reply(LESCO))
    outcome = ui_flow.run_batch(Session(), setup["bills"], setup["templates"], **setup["kwargs"])
    assert [r.status for r in outcome.rows] == ["failed", "ok"] and outcome.exit_code == 1
    assert outcome.rows[0].error and outcome.level1_rows == 2


def test_batch_inputs_are_validated_before_settings_or_any_request(tmp_path: Path) -> None:
    setup = batch_setup(tmp_path, reply(IESCO), reply(LESCO))
    loader = Counter()
    kwargs = {**setup["kwargs"], "settings_loader": loader}
    empty = tmp_path / "empty"
    empty.mkdir()
    for bills, templates in (
        ("", setup["templates"]),
        (str(tmp_path / "missing"), setup["templates"]),
        (setup["bills"], str(tmp_path / "missing")),
        (str(empty), setup["templates"]),  # templates name bills the folder lacks
    ):
        with pytest.raises(TemplateError):
            ui_flow.run_batch(Session(), bills, templates, **kwargs)
    with pytest.raises(TemplateError, match="required"):
        ui_flow.run_batch(
            Session(), setup["bills"], setup["templates"], **{**kwargs, "required": (3, 36)}
        )
    assert loader.calls == 0 and setup["models"].calls == []


def test_a_batch_configuration_error_makes_no_request_and_keeps_no_outcome(tmp_path: Path) -> None:
    setup = batch_setup(tmp_path, reply(IESCO), reply(LESCO))
    kwargs = {
        **setup["kwargs"],
        "settings_loader": Counter(ConfigError("GEMINI_API_KEY", "missing")),
    }
    session = Session()
    with pytest.raises(ConfigError):
        ui_flow.run_batch(session, setup["bills"], setup["templates"], **kwargs)
    assert setup["models"].calls == [] and session.batch is None


def test_the_default_folders_are_shown_relative_to_the_repository() -> None:
    default = ui_flow.default_bills_dir()
    assert default == (
        "" if not ui_flow.DEFAULT_BATCH_BILLS.is_dir() else "Challenge - 001/test/bills"
    )
    assert not default.startswith("/")
    assert ui_flow.default_templates_dir() == "source/data/templates"
    assert ui_flow.display_path(REPO_ROOT / "a" / "b") == "a/b"
    assert ui_flow.resolve_path("a/b") == REPO_ROOT / "a" / "b"
    assert ui_flow.resolve_path(str(Path.home() / "x")) == Path.home() / "x"


def test_scrub_paths_hides_the_repository_home_and_temp_locations() -> None:
    text = f"{REPO_ROOT}/x.png and {Path.home()}/y and {tempfile.gettempdir()}/z and /Users/bob/q"
    clean = ui_flow.scrub_paths(text)
    assert clean == "./x.png and ~/y and <temp>/z and ~/q"
    assert "/Users" not in ui_flow.scrub_paths("/home/alice/file.txt")


def test_an_error_view_never_shows_an_absolute_path() -> None:
    view = ui_flow.error_view(ConfigError("KEY", f"missing {REPO_ROOT}/source/.env"))
    assert str(REPO_ROOT) not in view.what + view.details and "./source/.env" in view.details


def test_an_upload_over_10_mb_is_refused_before_anything_is_stored() -> None:
    session = Session()
    assert ui_flow.MAX_UPLOAD_BYTES == 10 * 1024 * 1024
    with pytest.raises(ImageError, match="10 MB"):
        ui_flow.start_upload(session, b"x" * (ui_flow.MAX_UPLOAD_BYTES + 1), "big.png")
    assert session.upload is None


def sample_folder(tmp_path: Path) -> Path:
    for name in ("KESC_0004.png", "KESC_0008.png", "LESCO_0005.png", "IESCO_0004.png", "notes.txt"):
        (tmp_path / name).write_bytes(png() if name.endswith(".png") else b"text")
    return tmp_path


def test_sample_bills_list_names_only_in_provider_order(tmp_path: Path) -> None:
    samples = ui_flow.sample_bills(sample_folder(tmp_path))
    assert [x.label for x in samples] == [
        "IESCO sample 1",
        "KE sample 1",
        "KE sample 2",
        "LESCO sample 1",
    ]
    assert [x.provider for x in samples] == ["IESCO", "KE", "KE", "LESCO"]
    assert ui_flow.sample_bills(tmp_path / "missing") == []
    assert "KESC_0004" not in repr(samples)  # the file name is not shown, only the label


def test_a_sample_goes_through_the_normal_review_and_needs_explicit_approval(
    tmp_path: Path,
) -> None:
    sample = ui_flow.sample_bills(sample_folder(tmp_path))[0]
    session = Session()
    ui_flow.start_sample(session, sample)
    assert session.upload is not None and not ui_flow.can_extract(session)
    with pytest.raises(ApprovalRequired):
        ui_flow.extract(session, settings_loader=settings)
    ui_flow.approve(session)
    assert ui_flow.can_extract(session)


def test_an_unreadable_sample_is_a_clean_error(tmp_path: Path) -> None:
    sample = ui_flow.Sample("KE", 1, tmp_path / "gone.png")
    with pytest.raises(ImageError, match="could not be read"):
        ui_flow.start_sample(Session(), sample)


def test_extraction_reports_its_steps_in_order_and_sets_a_toast_once(tmp_path: Path) -> None:
    session, seen = approved(), list[str]()
    factory, models, _ = extraction_for(tmp_path, reply(IESCO))
    ui_flow.extract(
        session, settings_loader=settings, extractor_factory=factory, on_step=seen.append
    )
    assert seen == ["Masking", "Extracting", "Validating", "Answering", "Done"]
    assert tuple(seen[:4]) == ui_flow.PROCESS_STEPS
    assert session.notice == "Bill decoded" and len(models.calls) == 1


def test_step_reporting_does_not_change_the_result(tmp_path: Path) -> None:
    plain, stepped = approved(), approved()
    f1, _m1, _ = extraction_for(tmp_path / "a", reply(IESCO))
    f2, _m2, _ = extraction_for(tmp_path / "b", reply(IESCO))
    r1 = ui_flow.extract(plain, settings_loader=settings, extractor_factory=f1)
    r2 = ui_flow.extract(stepped, settings_loader=settings, extractor_factory=f2, on_step=print)
    assert r1.level1.model_dump(mode="json") == r2.level1.model_dump(mode="json")
    assert r1.status == r2.status and r1.answers == r2.answers


def test_a_failed_extraction_stops_the_steps_and_sets_no_toast(tmp_path: Path) -> None:
    session, seen = approved(), list[str]()
    factory, _m, _ = extraction_for(tmp_path, client_error())
    with pytest.raises(ModelError):
        ui_flow.extract(
            session, settings_loader=settings, extractor_factory=factory, on_step=seen.append
        )
    assert seen[:2] == ["Masking", "Extracting"] and "Done" not in seen
    assert session.notice is None


def test_folder_status_counts_bills_and_reviewed_entries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = sample_folder(tmp_path)
    entries = {
        "KESC_0004": SimpleNamespace(reviewed=True),
        "KESC_0008": SimpleNamespace(reviewed=False),
    }
    monkeypatch.setattr(ui_flow, "load_config", lambda: SimpleNamespace(entries=entries))
    assert ui_flow.folder_status(str(folder)) == (4, 1)
    assert ui_flow.folder_status(str(tmp_path / "missing")) is None
    assert ui_flow.folder_status("  ") is None

    def broken() -> object:
        raise RedactionError("bad")

    monkeypatch.setattr(ui_flow, "load_config", broken)
    assert ui_flow.folder_status(str(folder)) is None


# ------------------------------------------------------------------ failures are scoped (F1, F2)


def test_failures_are_kept_per_kind_and_read_by_kind() -> None:
    session = Session()
    ui_flow.fail(session, "ask", ModelError("a model problem"))
    ui_flow.fail(session, "batch", TemplateError("a folder problem"))
    assert ui_flow.failure_for(session, "upload", "extract") is None
    ask_failure = ui_flow.failure_for(session, "ask")
    assert ask_failure is not None and ask_failure.title == "Couldn't read this bill"
    batch_failure = ui_flow.failure_for(session, "batch")
    assert batch_failure is not None and batch_failure.title == "The batch inputs are not valid"
    ui_flow.clear_failures(session, "ask")
    assert ui_flow.failure_for(session, "ask") is None and ui_flow.failure_for(session, "batch")
    assert "failure" not in repr(session).replace("failures", "")  # one shape, no global field


def test_an_ask_or_batch_error_never_marks_the_extraction_as_failed() -> None:
    session = approved()
    ui_flow.fail(session, "ask", ModelError("x"))
    ui_flow.fail(session, "batch", TemplateError("y"))
    assert ui_flow.stepper_states(session) == {"Decode": "done", "Redact": "done", "Review": "done"}
    ui_flow.fail(session, "extract", ModelError("z"))
    assert ui_flow.stepper_states(session)["Extract"] == "failed"
    reason = get_args(redaction.Reason)[0]
    ui_flow.add_region(session, (0, 0, 20, 12), reason)  # a region change clears Extract's only
    assert ui_flow.failure_for(session, "extract") is None
    assert ui_flow.failure_for(session, "ask") and ui_flow.failure_for(session, "batch")


def test_each_action_clears_only_its_own_kind_of_failure(tmp_path: Path) -> None:
    session = done(tmp_path)
    for scope in ui_flow.SCOPES:
        ui_flow.fail(session, scope, ModelError("x"))
    with pytest.raises(UiInputError):
        ui_flow.ask(session, "   ")  # clears Ask, then refuses the empty question
    assert set(session.failures) == {"upload", "extract", "batch"}
    with pytest.raises(ApprovalRequired):
        ui_flow.extract(session)  # no upload any more: clears Extract before refusing
    assert set(session.failures) == {"upload", "batch"}
    with pytest.raises(TemplateError):
        ui_flow.run_batch(session, "", "")
    assert set(session.failures) == {"upload"}
    ui_flow.fail(session, "ask", ModelError("x"))
    ui_flow.start_upload(session, png(), "again.png")
    assert set(session.failures) == {"ask"}  # a new upload clears upload and extract failures
    ui_flow.reset_upload(session)
    assert set(session.failures) == {"ask"}


# ------------------------------------------------------------------ the conversation and the queue


def test_a_standard_question_joins_the_conversation_without_settings_or_a_model(
    tmp_path: Path,
) -> None:
    session = done(tmp_path)
    texts = ui_flow.question_texts()
    item = ui_flow.ask_standard(session, "Q4", texts["Q4"])  # the guard fixture forbids settings
    assert (
        session.history == [item] and item.source == "calculated" and item.question == texts["Q4"]
    )
    assert item.answer == session.result.answers["Q4"]  # type: ignore[union-attr]
    with pytest.raises(UiInputError):
        ui_flow.ask_standard(Session(), "Q4", texts["Q4"])


def test_the_batch_plan_is_announced_before_the_first_bill_and_progress_after_each(
    tmp_path: Path,
) -> None:
    setup = batch_setup(tmp_path, reply(IESCO), reply(LESCO))
    models = setup["models"]
    events: list[tuple[str, Any, int]] = []

    def on_plan(ids: list[str]) -> None:
        events.append(("plan", tuple(ids), len(models.calls)))

    def on_progress(number: int, _total: int, _result: BillResult) -> None:
        events.append(("done", number, len(models.calls)))

    ui_flow.run_batch(
        Session(), setup["bills"], setup["templates"], plan=on_plan, progress=on_progress,
        **setup["kwargs"],
    )  # fmt: skip
    assert events == [("plan", BILLS, 0), ("done", 1, 1), ("done", 2, 2)]


def test_no_plan_is_announced_when_the_inputs_are_not_valid(tmp_path: Path) -> None:
    setup = batch_setup(tmp_path, reply(IESCO), reply(LESCO))
    seen: list[Any] = []
    with pytest.raises(TemplateError):
        ui_flow.run_batch(Session(), "", setup["templates"], plan=seen.append, **setup["kwargs"])
    assert seen == [] and setup["models"].calls == []


def test_charge_shares_size_the_bars_and_leave_every_amount_alone() -> None:
    lines = [
        SimpleNamespace(label="Energy", type="energy_charge", amount=Decimal("750")),
        SimpleNamespace(label="Subsidy", type="subsidy", amount=Decimal("-100")),
        SimpleNamespace(label="Fixed", type="fixed_charge", amount=Decimal("250")),
    ]
    shares = ui_flow.charge_shares(lines)
    assert [s.fraction for s in shares] == [0.75, 0.0, 0.25]
    assert [s.amount for s in shares] == [Decimal("750"), Decimal("-100"), Decimal("250")]
    assert shares[0].type == "energy charge" and shares[1].label == "Subsidy"
    assert ui_flow.charge_shares([]) == []
    zero = [SimpleNamespace(label="Zero", type="x", amount=Decimal(0))]
    assert [s.fraction for s in ui_flow.charge_shares(zero)] == [0.0]


# ------------------------------------------------------------------ where a free-form question goes


def test_a_free_form_question_is_logged_only_in_the_local_rendered_prompt_field(
    tmp_path: Path,
) -> None:
    """SPEC §16.3 stores ``rendered_prompt`` in the local, git-ignored interaction log.

    So the question text *is* in that one field (the Stage 17 contract, and test_freeform checks it
    too). This pins where it may be: that field only, never another record field, never the cache
    or any other file, and the log folder is git-ignored.
    """
    question = "CANARY-QUESTION-9137 what do I owe?"
    session = done(tmp_path)
    fake, log_path = client(tmp_path, FakeModels(ok("You owe PKR 2,500.")))
    ui_flow.ask(session, question, settings_loader=settings, client_factory=lambda _s: fake)
    logged = records(log_path)  # the extraction that made the bill shares this file
    assert [r["kind"] for r in logged] == ["extraction", "freeform"]
    holders = [
        (r["kind"], k)
        for r in logged
        for k, v in r.items()
        if question in json.dumps(v, ensure_ascii=False)
    ]
    assert holders == [("freeform", "rendered_prompt")]
    elsewhere = [
        p.name
        for p in tmp_path.rglob("*")
        if p.is_file() and p != log_path and question in p.read_bytes().decode("utf-8", "ignore")
    ]
    assert elsewhere == []
    assert LLM_LOG_PATH.relative_to(REPO_ROOT).parts[:2] == ("source", "logs")
    assert "/source/logs/" in (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")


# ------------------------------------------------------------------ drawing a region (stage 09f)


def selection(x: list[Any], y: list[Any]) -> dict[str, Any]:
    return {"brush": {"x": x, "y": y}}


def test_a_dragged_box_becomes_pixel_coordinates_clamped_to_the_image() -> None:
    box = ui_flow.box_from_selection
    assert box(selection([2.2, 20.7], [3.1, 12.0]), 200, 120) == (2, 3, 21, 12)
    assert box(selection([20.0, 2.0], [12.0, 3.0]), 200, 120) == (2, 3, 20, 12)  # any direction
    assert box(selection([-5.0, 300.0], [-1.0, 500.0]), 200, 120) == (0, 0, 200, 120)  # clamped


def test_nothing_usable_is_selected_for_a_click_an_empty_or_a_malformed_selection() -> None:
    box = ui_flow.box_from_selection
    assert box({}, 200, 120) is None and box(None, 200, 120) is None
    assert box({"brush": {}}, 200, 120) is None
    assert box(selection([10.0, 11.0], [10.0, 60.0]), 200, 120) is None  # a sliver, 1 px wide
    assert box(selection(["a", "b"], [1.0, 9.0]), 200, 120) is None
    assert box(selection([5.0], [1.0, 9.0]), 200, 120) is None


def test_a_drawn_region_gives_the_same_masked_output_as_the_same_region_typed() -> None:
    drawn, typed = opened(), opened()
    assert drawn.upload is not None and typed.upload is not None
    width, height = drawn.upload.entry.width, drawn.upload.entry.height
    picked = ui_flow.box_from_selection(selection([4.0, 40.0], [6.0, 30.0]), width, height)
    assert picked == (4, 6, 40, 30)
    ui_flow.add_region(drawn, picked, "other")
    ui_flow.add_region(typed, (4, 6, 40, 30), "other")
    assert drawn.upload.entry.regions == typed.upload.entry.regions
    one, two = ui_flow.current_preview(drawn.upload), ui_flow.current_preview(typed.upload)
    assert one.image.tobytes() == two.image.tobytes()
    assert one.regions_sha256 == two.regions_sha256 and one.mask_count == two.mask_count == 1
    assert one.image.getpixel((10, 10)) == (0, 0, 0)  # the mask is solid
    for session in (drawn, typed):
        assert not ui_flow.can_extract(session)  # a drawn region needs the same approval
        ui_flow.approve(session)
        assert ui_flow.can_extract(session)


def test_a_drawn_box_is_validated_like_a_typed_one_and_clearing_changes_only_the_key() -> None:
    session = opened()
    assert session.upload is not None and session.upload.canvas_n == 0
    with pytest.raises(UiInputError):
        ui_flow.add_region(session, (0, 0, 9999, 9999), "other")
    ui_flow.clear_selection(session)
    assert session.upload.canvas_n == 1 and session.upload.entry.regions == []


def test_the_redact_step_status_carries_the_real_count() -> None:
    session = opened()
    assert ui_flow.stepper_details(session) == {"Redact": "0 masked"}
    ui_flow.add_region(session, (2, 2, 20, 12), "person_name")
    assert ui_flow.stepper_details(session) == {"Redact": "1 masked"}
    assert ui_flow.stepper_details(Session()) == {}
    assert ui_flow.DRAW_REASONS[0] == "other" and len(set(ui_flow.DRAW_REASONS)) == 15
