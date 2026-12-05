"""Regression tests for the Stage 08 audit: atomic output, unexpected errors, re-extraction
failure, expected bills, required row counts and verification of unknown question IDs."""

from __future__ import annotations

import csv
import json
import os
from pathlib import Path
from typing import Any

import pytest
from factories import make_bill
from support import ScriptedModels, bills_folder, client_error, make_extractor, reply, settings
from test_exporter import BILLS, QUESTIONS, mutate, ok_result, rows, write_templates

import exporter
import pipeline
import run_batch
from config import TemplateError
from exporter import LEVEL1_FILE, LEVEL2_FILE, Templates, read_templates
from pipeline import process_folder

IESCO = make_bill(provider="IESCO", tariff="SECRET-T").model_dump_json()
KE_BILL = make_bill(provider="KE").model_dump_json()
SMALL = (3, 36)
HIDDEN = "-".join(["SECRET", "VALUE", str(1234567)])


def templates_and_results(tmp_path: Path) -> tuple[Templates, dict[str, Any]]:
    templates = read_templates(write_templates(tmp_path / "templates"))
    return templates, {b: ok_result(b) for b in BILLS}


def names(folder: Path) -> list[str]:
    return sorted(p.name for p in folder.iterdir())


# ------------------------------------------------------------------ 2. atomic publication


def test_publish_writes_both_files_and_leaves_no_temporaries_or_other_files(
    tmp_path: Path,
) -> None:
    templates, results = templates_and_results(tmp_path)
    out = tmp_path / "out"
    out.mkdir()
    (out / "notes.txt").write_text("keep me", encoding="utf-8")
    assert exporter.publish_outputs(templates, results, out, level1_rows=3, level2_rows=36) == []
    assert names(out) == [LEVEL1_FILE, LEVEL2_FILE, "notes.txt"]
    assert (out / "notes.txt").read_text(encoding="utf-8") == "keep me"


def test_a_verification_failure_publishes_neither_file(tmp_path: Path) -> None:
    templates, results = templates_and_results(tmp_path)
    results["IESCO_0003"].answers["Q1"] = ""  # an empty cell cannot be published
    out = tmp_path / "out"
    problems = exporter.publish_outputs(templates, results, out, level1_rows=3, level2_rows=36)
    assert any("a cell is empty" in p for p in problems)
    assert names(out) == []


def test_a_write_error_leaves_no_files_and_no_temporaries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    templates, results = templates_and_results(tmp_path)
    real, calls = exporter._write, []

    def failing(path: Path, header: list[str], body: Any) -> None:
        calls.append(path.name)
        if len(calls) == 2:
            raise OSError("disk full")
        real(path, header, body)

    monkeypatch.setattr(exporter, "_write", failing)
    out = tmp_path / "out"
    with pytest.raises(OSError, match="disk full"):
        exporter.publish_outputs(templates, results, out, level1_rows=3, level2_rows=36)
    assert len(calls) == 2 and names(out) == []


def test_a_failure_between_the_two_renames_removes_the_first_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    templates, results = templates_and_results(tmp_path)
    real, count = os.replace, []

    def failing(src: Any, dst: Any) -> None:
        count.append(dst)
        if len(count) == 2:
            raise OSError("rename failed")
        real(src, dst)

    monkeypatch.setattr("exporter.os.replace", failing)
    out = tmp_path / "out"
    with pytest.raises(OSError, match="rename failed"):
        exporter.publish_outputs(templates, results, out, level1_rows=3, level2_rows=36)
    assert names(out) == []


def test_an_interruption_leaves_no_pair_and_no_temporaries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    templates, results = templates_and_results(tmp_path)

    def interrupted(*_args: Any) -> list[str]:
        raise KeyboardInterrupt

    monkeypatch.setattr(exporter, "verify_files", interrupted)
    out = tmp_path / "out"
    with pytest.raises(KeyboardInterrupt):
        exporter.publish_outputs(templates, results, out, level1_rows=3, level2_rows=36)
    assert names(out) == []


def test_retire_stale_moves_an_old_pair_aside_and_touches_nothing_else(tmp_path: Path) -> None:
    out = tmp_path / "out"
    out.mkdir()
    for name in (LEVEL1_FILE, LEVEL2_FILE, "other.csv", f".{LEVEL1_FILE}.tmp"):
        (out / name).write_text(name, encoding="utf-8")
    exporter.retire_stale(out)
    assert names(out) == [f"{LEVEL1_FILE}.stale", f"{LEVEL2_FILE}.stale", "other.csv"]
    assert (out / f"{LEVEL1_FILE}.stale").read_text(encoding="utf-8") == LEVEL1_FILE
    exporter.retire_stale(tmp_path / "missing")  # no folder, no error


def failing_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, **options: Any
) -> tuple[int, Path, Path]:
    folder, config = bills_folder(tmp_path, ("IESCO_0001",))
    templates = write_templates(tmp_path / "templates", ["IESCO_0001"])
    out = tmp_path / "out"
    out.mkdir()
    for name in (LEVEL1_FILE, LEVEL2_FILE, "keep.txt"):
        (out / name).write_text("old run", encoding="utf-8")
    extractor, _ = make_extractor(tmp_path, ScriptedModels(reply(IESCO)))
    monkeypatch.setattr(run_batch, "load_config", lambda _p: config)
    code = run_batch.main(
        ["--bills", str(folder), "--templates", str(templates), "--out", str(out)],
        settings_loader=settings, extractor_factory=lambda _s: extractor,
        runs_dir=tmp_path / "runs", error_log=tmp_path / "errors.log",
        required_rows=(1, 12), **options,
    )  # fmt: skip
    return code, out, tmp_path


def test_a_failed_run_never_leaves_the_old_pair_looking_current(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder, config = bills_folder(tmp_path, ("IESCO_0001",))
    out = tmp_path / "out"
    out.mkdir()
    for name in (LEVEL1_FILE, LEVEL2_FILE, "keep.txt"):
        (out / name).write_text("old run", encoding="utf-8")
    monkeypatch.setattr(run_batch, "load_config", lambda _p: config)
    code = run_batch.main(
        ["--bills", str(folder), "--templates", str(tmp_path / "none"), "--out", str(out)],
        settings_loader=settings, runs_dir=tmp_path / "runs", error_log=tmp_path / "e.log",
    )  # fmt: skip
    assert code == run_batch.EXIT_FAILED
    assert names(out) == ["keep.txt", f"{LEVEL1_FILE}.stale", f"{LEVEL2_FILE}.stale"]


def test_a_publish_io_error_is_a_controlled_failure_with_no_pair(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def broken(*_args: Any, **_kwargs: Any) -> list[str]:
        raise OSError("read-only file system")

    monkeypatch.setattr(exporter, "publish_outputs", broken)
    code, out, base = failing_run(tmp_path, monkeypatch)
    assert code == run_batch.EXIT_FAILED
    assert names(out) == ["keep.txt", f"{LEVEL1_FILE}.stale", f"{LEVEL2_FILE}.stale"]
    err = capsys.readouterr().err
    assert "could not be published (OSError)" in err and "read-only" not in err
    (report,) = (base / "runs").glob("*/report.json")
    assert json.loads(report.read_text(encoding="utf-8"))["exit_code"] == 1


def test_a_report_io_error_is_a_controlled_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def broken(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
        raise OSError("no space")

    monkeypatch.setattr(run_batch, "build_report", broken)
    code, out, _ = failing_run(tmp_path, monkeypatch)
    assert code == run_batch.EXIT_FAILED
    assert "report NOT written (OSError)" in capsys.readouterr().out
    assert LEVEL1_FILE in names(out)  # the verified pair itself was published


def test_an_unusable_output_location_is_a_controlled_failure(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    blocker = tmp_path / "out"
    blocker.write_text("a file, not a folder", encoding="utf-8")
    folder, _ = bills_folder(tmp_path, ("IESCO_0001",))
    templates = write_templates(tmp_path / "templates", ["IESCO_0001"])
    code = run_batch.main(
        ["--bills", str(folder), "--templates", str(templates), "--out", str(blocker / "sub")],
        settings_loader=settings, runs_dir=tmp_path / "runs", error_log=tmp_path / "e.log",
        required_rows=(1, 12),
    )  # fmt: skip
    assert code == run_batch.EXIT_FAILED
    assert "STOPPED, no CSV files were written" in capsys.readouterr().err


# ------------------------------------------------------------------ 3. unexpected exceptions


def test_an_unexpected_exception_fails_only_that_bill_and_logs_a_trace(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder, config = bills_folder(tmp_path, ("IESCO_0001", "IESCO_0002", "IESCO_0003"))
    real = pipeline.normalize  # type: ignore[attr-defined]
    seen = []

    def flaky(bill: Any) -> Any:
        seen.append(1)
        if len(seen) == 2:
            raise RuntimeError(HIDDEN)
        return real(bill)

    monkeypatch.setattr("pipeline.normalize", flaky)
    ex, _ = make_extractor(tmp_path, ScriptedModels(*[reply(IESCO)] * 3))
    log = tmp_path / "logs" / "errors.log"
    results = process_folder(folder, extractor=ex, config=config, error_log=log)
    assert [r.status for r in results] == ["ok", "failed", "ok"]
    assert "RuntimeError" in results[1].error and "SECRET" not in results[1].error
    assert results[1].answers and results[1].level1.provider == "IESCO"
    trace = log.read_text(encoding="utf-8")
    assert "IESCO_0002" in trace and "flaky" in trace and "RuntimeError" in trace
    assert "SECRET" not in trace and "1234567" not in trace


def test_an_unwritable_error_log_does_not_stop_the_batch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder, config = bills_folder(tmp_path, ("IESCO_0001",))
    monkeypatch.setattr("pipeline.normalize", lambda _b: 1 / 0)
    ex, _ = make_extractor(tmp_path, ScriptedModels(reply(IESCO)))
    blocked = tmp_path / "file"
    blocked.write_text("x", encoding="utf-8")
    (result,) = process_folder(folder, extractor=ex, config=config, error_log=blocked / "e.log")
    assert result.status == "failed"


def test_keyboard_interrupt_is_not_swallowed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder, config = bills_folder(tmp_path, ("IESCO_0001",))

    def stop(_b: Any) -> Any:
        raise KeyboardInterrupt

    monkeypatch.setattr("pipeline.normalize", stop)
    ex, _ = make_extractor(tmp_path, ScriptedModels(reply(IESCO)))
    with pytest.raises(KeyboardInterrupt):
        process_folder(folder, extractor=ex, config=config, error_log=tmp_path / "e.log")


def test_a_bug_while_starting_the_batch_is_a_controlled_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    folder, config = bills_folder(tmp_path, ("IESCO_0001",))
    templates = write_templates(tmp_path / "templates", ["IESCO_0001"])

    def broken(_s: Any) -> Any:
        raise RuntimeError("SECRET-VALUE")

    monkeypatch.setattr(run_batch, "load_config", lambda _p: config)
    code = run_batch.main(
        ["--bills", str(folder), "--templates", str(templates), "--out", str(tmp_path / "o")],
        settings_loader=settings, extractor_factory=broken, runs_dir=tmp_path / "runs",
        error_log=tmp_path / "e.log", required_rows=(1, 12),
    )  # fmt: skip
    assert code == run_batch.EXIT_FAILED
    err = capsys.readouterr().err
    assert "unexpected RuntimeError" in err and "SECRET" not in err
    assert "RuntimeError" in (tmp_path / "e.log").read_text(encoding="utf-8")
    assert not (tmp_path / "o" / LEVEL1_FILE).exists()


def test_a_batch_survives_an_unexpected_bill_error_and_exits_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder, config = bills_folder(tmp_path, ("IESCO_0001", "IESCO_0002"))
    templates = write_templates(tmp_path / "templates", ["IESCO_0001", "IESCO_0002"])
    real, seen = pipeline.normalize, []  # type: ignore[attr-defined]

    def flaky(bill: Any) -> Any:
        seen.append(1)
        if len(seen) == 1:
            raise ValueError("boom")
        return real(bill)

    monkeypatch.setattr("pipeline.normalize", flaky)
    monkeypatch.setattr(run_batch, "load_config", lambda _p: config)
    ex, _ = make_extractor(tmp_path, ScriptedModels(reply(IESCO), reply(IESCO)))
    out = tmp_path / "o"
    code = run_batch.main(
        ["--bills", str(folder), "--templates", str(templates), "--out", str(out)],
        settings_loader=settings, extractor_factory=lambda _s: ex, runs_dir=tmp_path / "runs",
        error_log=tmp_path / "e.log", required_rows=(2, 24),
    )  # fmt: skip
    assert code == run_batch.EXIT_FAILED
    assert [r[0] for r in rows(out / LEVEL1_FILE)[1:]] == ["IESCO_0001", "IESCO_0002"]
    assert "Traceback" not in (tmp_path / "e.log").read_text(encoding="utf-8")  # frames only


# ------------------------------------------------------------------ 4. re-extraction failure


def test_a_failed_reextraction_keeps_the_first_extraction_flagged(tmp_path: Path) -> None:
    folder, config = bills_folder(tmp_path, ("KESC_0001",))
    models = ScriptedModels(reply(IESCO), client_error())
    ex, _ = make_extractor(tmp_path, models)
    (result,) = process_folder(folder, extractor=ex, config=config, error_log=tmp_path / "e.log")
    assert result.status == "provider_mismatch" and result.provider_status == "provider_mismatch"
    assert result.reextracted and "first extraction was kept" in result.error
    assert result.extracted is not None and result.extracted.provider == "IESCO"
    assert result.level1.provider == "KE" and len(result.answers) == 12
    assert len(models.calls) == 2


def test_a_failed_reextraction_after_an_invalid_repair_also_keeps_the_first(
    tmp_path: Path,
) -> None:
    folder, config = bills_folder(tmp_path, ("KESC_0001",))
    ex, _ = make_extractor(tmp_path, ScriptedModels(reply(IESCO), reply("{}"), reply("{}")))
    (result,) = process_folder(folder, extractor=ex, config=config, error_log=tmp_path / "e.log")
    assert result.status == "provider_mismatch" and result.extracted is not None


# ------------------------------------------------------------------ 5. expected bills


def test_expected_bills_come_from_both_templates(tmp_path: Path) -> None:
    folder = write_templates(tmp_path / "t", ["A_1", "B_1"])
    with (folder / LEVEL2_FILE).open("a", encoding="utf-8", newline="") as handle:
        csv.writer(handle).writerows(["C_1", q, text, ""] for q, text in QUESTIONS.items())
    templates = read_templates(folder)
    assert templates.bill_ids == ["A_1", "B_1", "C_1"]
    with pytest.raises(TemplateError, match="do not name the same bills"):
        templates.check_shape(2, len(templates.level2))


def test_missing_results_and_empty_runs_are_never_exit_zero() -> None:
    ok = pipeline.BillResult("IESCO_0001", "ok", pipeline.failed_result("IESCO_0001", "").level1)
    assert run_batch.exit_code([ok], [], ["IESCO_0001"]) == run_batch.EXIT_OK
    assert run_batch.exit_code([ok], [], ["IESCO_0001", "IESCO_0002"]) == run_batch.EXIT_FAILED
    assert run_batch.exit_code([], [], ["IESCO_0001"]) == run_batch.EXIT_FAILED
    assert run_batch.exit_code([], []) == run_batch.EXIT_FAILED


def test_an_empty_template_set_stops_the_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = write_templates(tmp_path / "t", [])
    code = run_batch.main(
        ["--templates", str(folder), "--out", str(tmp_path / "o")],
        runs_dir=tmp_path / "runs", error_log=tmp_path / "e.log", required_rows=(0, 0),
    )  # fmt: skip
    assert code == run_batch.EXIT_FAILED and "name no bills" in capsys.readouterr().err


# ------------------------------------------------------------------ 6. required 10 and 120 rows


def ten_bills() -> list[str]:
    return [f"IESCO_{n:04d}" for n in range(1, 11)]


def test_the_required_shape_is_ten_and_one_hundred_twenty(tmp_path: Path) -> None:
    assert (exporter.REQUIRED_LEVEL1_ROWS, exporter.REQUIRED_LEVEL2_ROWS) == (10, 120)
    templates = read_templates(write_templates(tmp_path / "ten", ten_bills()))
    templates.check_shape()  # the defaults
    results = {b: ok_result(b) for b in ten_bills()}
    assert exporter.publish_outputs(templates, results, tmp_path / "out") == []
    assert len(rows(tmp_path / "out" / LEVEL1_FILE)) == 11
    assert len(rows(tmp_path / "out" / LEVEL2_FILE)) == 121


def test_a_template_with_other_counts_is_rejected_even_if_it_is_consistent(
    tmp_path: Path,
) -> None:
    nine = read_templates(write_templates(tmp_path / "nine", ten_bills()[:9]))
    with pytest.raises(TemplateError, match="10 and 120 are required"):
        nine.check_shape()
    problems = exporter.publish_outputs(
        nine, {b: ok_result(b) for b in ten_bills()[:9]}, tmp_path / "o"
    )
    assert any("9 rows, 10 are required" in p for p in problems)
    assert any("108 rows, 120 are required" in p for p in problems)
    assert names(tmp_path / "o") == []


def test_the_batch_stops_before_any_request_when_the_templates_are_not_10_and_120(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    folder, config = bills_folder(tmp_path, ("IESCO_0001",))
    templates = write_templates(tmp_path / "templates", ["IESCO_0001"])
    models = ScriptedModels()
    ex, _ = make_extractor(tmp_path, models)
    monkeypatch.setattr(run_batch, "load_config", lambda _p: config)
    code = run_batch.main(
        ["--bills", str(folder), "--templates", str(templates), "--out", str(tmp_path / "o")],
        settings_loader=settings, extractor_factory=lambda _s: ex, runs_dir=tmp_path / "runs",
        error_log=tmp_path / "e.log",
    )  # fmt: skip
    assert code == run_batch.EXIT_FAILED and "10 and 120 are required" in capsys.readouterr().err
    assert models.calls == []


# ------------------------------------------------------------------ 7. unknown question IDs


def test_verification_reports_an_unknown_question_id_instead_of_raising(tmp_path: Path) -> None:
    templates, results = templates_and_results(tmp_path)
    out = tmp_path / "out"
    exporter.write_outputs(templates, results, out)
    mutate(out / LEVEL2_FILE, lambda t: t[2].__setitem__(1, "Q99"))
    problems = exporter.verify_outputs(templates, out, 3, 36)
    assert any("question_id differs" in p for p in problems)
    assert any("missing, repeated or unknown" in p for p in problems)
    assert not any("Q99" in p for p in problems)


def test_verification_reports_a_repeated_or_missing_question_id(tmp_path: Path) -> None:
    templates, results = templates_and_results(tmp_path)
    out = tmp_path / "out"
    exporter.write_outputs(templates, results, out)

    def drop_and_repeat(table: list[list[str]]) -> None:
        table[1][1] = table[2][1]

    mutate(out / LEVEL2_FILE, drop_and_repeat)
    assert any(
        "missing, repeated or unknown" in p for p in exporter.verify_outputs(templates, out, 3, 36)
    )


def test_verification_requires_both_files_to_name_the_same_bills(tmp_path: Path) -> None:
    templates, results = templates_and_results(tmp_path)
    out = tmp_path / "out"
    exporter.write_outputs(templates, results, out)
    mutate(out / LEVEL1_FILE, lambda t: t[1].__setitem__(0, "OTHER_1"))
    problems = exporter.verify_outputs(templates, out, 3, 36)
    assert "the two files do not name the same bills" in problems


def test_csv_module_still_reads_the_published_pair(tmp_path: Path) -> None:
    templates, results = templates_and_results(tmp_path)
    assert (
        exporter.publish_outputs(templates, results, tmp_path / "o", level1_rows=3, level2_rows=36)
        == []
    )
    with (tmp_path / "o" / LEVEL2_FILE).open(encoding="utf-8", newline="") as handle:
        assert len(list(csv.reader(handle))) == 37
