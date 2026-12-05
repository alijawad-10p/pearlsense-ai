"""Batch runner tests (SPEC §14): exit codes, failures, outputs, report. Fake SDK; no network."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from factories import make_bill
from support import ScriptedModels, bills_folder, client_error, make_extractor, reply, settings
from test_exporter import QUESTIONS, rows, write_templates

import exporter
import run_batch
from config import ConfigError, Settings
from extractor import Extractor
from pipeline import BillResult, failed_result

IESCO = make_bill(provider="IESCO", tariff="SECRET-T").model_dump_json()
LESCO = make_bill(provider="LESCO", tariff="SECRET-T").model_dump_json()
BILLS = ["IESCO_0001", "LESCO_0002"]


class Setup:
    def __init__(self, tmp_path: Path, approved: tuple[str, ...], unapproved: tuple[str, ...] = ()):
        self.tmp = tmp_path
        self.folder, self.config = bills_folder(tmp_path, approved, unapproved)
        self.templates = write_templates(tmp_path / "templates", [*approved, *unapproved])
        self.required = (len(approved) + len(unapproved), 12 * (len(approved) + len(unapproved)))
        self.out = tmp_path / "out"
        self.runs = tmp_path / "runs"

    def run(
        self,
        models: ScriptedModels,
        *extra: str,
        monkeypatch: pytest.MonkeyPatch,
        seen: list[Settings] | None = None,
    ) -> int:
        extractor, _ = make_extractor(self.tmp, models)

        def factory(s: Settings) -> Extractor:
            if seen is not None:
                seen.append(s)
            return extractor

        monkeypatch.setattr(run_batch, "load_config", lambda _path: self.config)
        return run_batch.main(
            ["--bills", str(self.folder), "--templates", str(self.templates),
             "--out", str(self.out), *extra],
            settings_loader=settings, extractor_factory=factory, runs_dir=self.runs,
            error_log=self.tmp / "errors.log", required_rows=self.required,
        )  # fmt: skip

    def report(self) -> dict[str, Any]:
        (path,) = self.runs.glob("*/report.json")
        data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        return data


def test_a_clean_run_writes_verified_csvs_and_a_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    setup = Setup(tmp_path, tuple(BILLS))
    code = setup.run(ScriptedModels(reply(IESCO), reply(LESCO)), monkeypatch=monkeypatch)
    assert code == run_batch.EXIT_OK
    templates = exporter.read_templates(setup.templates)
    assert exporter.verify_outputs(templates, setup.out, *setup.required) == []
    assert [r[0] for r in rows(setup.out / "level1.csv")[1:]] == BILLS
    assert len(rows(setup.out / "level2.csv")) == 1 + 2 * 12
    report = setup.report()
    assert (
        report["exit_code"] == 0
        and report["model"] == "model-x"
        and report["verification_problems"] == []
    )
    assert [b["status"] for b in report["bills"]] == ["ok", "ok"]
    prompts = {p["name"]: p["version"] for p in report["prompts"]}
    assert prompts == {"extraction": "extraction-v1", "schema_repair": "schema_repair-v1"}
    assert len(str(report["response_schema_sha256"])) == 64
    out = capsys.readouterr().out
    assert "2 ok, 0 provider_mismatch, 0 failed" in out and "verification: passed" in out
    assert "SECRET-T" not in out and "SECRET-T" not in json.dumps(report)


def test_a_failed_bill_does_not_stop_the_others_and_exits_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    setup = Setup(tmp_path, ("IESCO_0001", "LESCO_0003"), ("LESCO_0002",))
    code = setup.run(ScriptedModels(reply(IESCO), reply(LESCO)), monkeypatch=monkeypatch)
    assert code == run_batch.EXIT_FAILED
    level1 = rows(setup.out / "level1.csv")
    assert [r[0] for r in level1[1:]] == ["IESCO_0001", "LESCO_0003", "LESCO_0002"]
    failed = json.loads(level1[3][1])
    assert failed["provider"] == "LESCO" and failed["units_consumed"] is None
    level2 = [r for r in rows(setup.out / "level2.csv")[1:] if r[0] == "LESCO_0002"]
    assert len(level2) == 12 and all("couldn't be read" in r[3] for r in level2)
    assert [b["status"] for b in setup.report()["bills"]] == ["ok", "ok", "failed"]


def test_a_model_error_fails_only_that_bill(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    setup = Setup(tmp_path, tuple(BILLS))
    code = setup.run(ScriptedModels(client_error(), reply(LESCO)), monkeypatch=monkeypatch)
    assert code == run_batch.EXIT_FAILED
    statuses = [b["status"] for b in setup.report()["bills"]]
    assert statuses == ["failed", "ok"]


def test_a_persistent_provider_mismatch_exits_two_with_the_expected_provider(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    setup = Setup(tmp_path, ("KESC_0001",))
    code = setup.run(ScriptedModels(reply(IESCO), reply(IESCO)), monkeypatch=monkeypatch)
    assert code == run_batch.EXIT_REVIEW
    assert json.loads(rows(setup.out / "level1.csv")[1][1])["provider"] == "KE"
    (bill,) = setup.report()["bills"]
    assert bill["status"] == "provider_mismatch" and bill["reextracted"] is True


def test_a_verification_failure_exits_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    setup = Setup(tmp_path, ("IESCO_0001",))
    monkeypatch.setattr(exporter, "verify_files", lambda *_: ["level1.csv: something is off"])
    code = setup.run(ScriptedModels(reply(IESCO)), monkeypatch=monkeypatch)
    captured = capsys.readouterr()
    assert code == run_batch.EXIT_FAILED and "1 problem(s)" in captured.out
    assert "something is off" in captured.err
    assert setup.report()["verification_problems"] == ["level1.csv: something is off"]


def test_cache_and_no_cache_flags(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    setup = Setup(tmp_path, ("IESCO_0001",))
    setup.run(ScriptedModels(reply(IESCO)), monkeypatch=monkeypatch)
    models = ScriptedModels()
    assert setup.run(models, monkeypatch=monkeypatch) == 0 and models.calls == []
    reports = [json.loads(p.read_text(encoding="utf-8")) for p in setup.runs.glob("*/report.json")]
    assert sorted(r["cache_hits"] for r in reports) == [0, 1]
    fresh = ScriptedModels(reply(IESCO))
    assert setup.run(fresh, "--no-cache", monkeypatch=monkeypatch) == 0 and len(fresh.calls) == 1


def test_the_stage_flag_reaches_the_settings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    setup = Setup(tmp_path, ("IESCO_0001",))
    seen: list[Settings] = []
    setup.run(ScriptedModels(reply(IESCO)), "--stage", "08", monkeypatch=monkeypatch, seen=seen)
    assert [s.stage for s in seen] == ["08"]


@pytest.mark.parametrize("problem", ["templates", "image", "config"])
def test_a_run_that_cannot_start_writes_nothing_and_exits_one(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    problem: str,
) -> None:
    setup = Setup(tmp_path, ("IESCO_0001",))
    models = ScriptedModels()
    if problem == "templates":
        (setup.templates / "level1.csv").unlink()
    elif problem == "image":
        (setup.folder / "IESCO_0001.png").unlink()
    extractor, _ = make_extractor(tmp_path, models)
    monkeypatch.setattr(run_batch, "load_config", lambda _path: setup.config)

    def loader() -> Settings:
        if problem == "config":
            raise ConfigError("GEMINI_API_KEY", "set your Gemini API key")
        return settings()

    args = ["--bills", str(setup.folder), "--templates", str(setup.templates)]
    code = run_batch.main(
        [*args, "--out", str(setup.out)],
        settings_loader=loader, extractor_factory=lambda _s: extractor, runs_dir=setup.runs,
        error_log=tmp_path / "errors.log", required_rows=setup.required,
    )  # fmt: skip
    assert (
        code == run_batch.EXIT_FAILED
        and "STOPPED, no CSV files were written" in capsys.readouterr().err
    )
    assert models.calls == [] and not setup.out.exists() and not setup.runs.exists()


def test_exit_code_rules() -> None:
    ok = BillResult("IESCO_0001", "ok", failed_result("IESCO_0001", "").level1)
    mismatch = BillResult("KESC_0001", "provider_mismatch", ok.level1)
    failed = failed_result("LESCO_0002", "x")
    assert run_batch.exit_code([ok], []) == 0
    assert run_batch.exit_code([ok, mismatch], []) == 2
    assert run_batch.exit_code([ok, mismatch, failed], []) == 1
    assert run_batch.exit_code([ok], ["a problem"]) == 1


def test_defaults_use_the_documented_folders() -> None:
    assert run_batch.DEFAULT_BILLS.parts[-4:] == ("data", "challenge", "test", "bills")
    assert run_batch.RUNS_DIR.parts[-2:] == ("logs", "runs") and len(QUESTIONS) == 12
