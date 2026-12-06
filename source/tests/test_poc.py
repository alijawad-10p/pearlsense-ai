"""Proof-of-concept runner tests (SPEC §9.10). Synthetic image, fake SDK, no network, no .env."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from factories import make_bill
from PIL import Image
from pydantic import ValidationError

import imaging
import poc
import redaction
from config import CHALLENGE_DIR, Settings
from gemini_client import GeminiClient
from interaction_log import InteractionLog
from schemas import ExtractedBill

KEY = "AIza" + "y" * 35
SIZE = (80, 60)


def setup_bill(
    tmp_path: Path, *, approved: bool = True, name: str = poc.BILL_ID
) -> tuple[Path, Path]:
    folder = tmp_path / "bills"
    folder.mkdir()
    image = Image.new("RGB", SIZE, (170, 130, 80))
    for x in range(0, SIZE[0], 5):
        image.putpixel((x, 3), (10, 50, 200))
    path = folder / f"{name}.png"
    image.save(path)
    loaded, digest = imaging.load_image(path)
    entry = redaction.Entry(
        original_sha256=digest, width=SIZE[0], height=SIZE[1], reviewed=False,
        regions=[redaction.Region(box=(5, 5, 30, 20), reason="person_name")],
    )  # fmt: skip
    if approved:
        entry = redaction.approve(entry, redaction.preview(loaded, digest, name, entry))
    registry = tmp_path / "reg.json"
    redaction.save_config(redaction.RedactionConfig.model_validate({name: entry}), registry)
    return folder, registry


class Boom:
    def __call__(self, *_a: Any, **_k: Any) -> Any:
        raise AssertionError("must not be called")


class FakeModels:
    def __init__(self, text: str) -> None:
        self.text, self.calls = text, 0

    def generate_content(self, **_kwargs: Any) -> Any:
        self.calls += 1
        return SimpleNamespace(
            text=self.text, model_version="m-1",
            candidates=[SimpleNamespace(finish_reason=SimpleNamespace(name="STOP"))],
            prompt_feedback=None,
            usage_metadata=SimpleNamespace(
                prompt_token_count=1, candidates_token_count=2, total_token_count=3
            ),
        )  # fmt: skip


def settings() -> Settings:
    return Settings("google", "model-x", KEY, 3072, "")


def run_send(tmp_path: Path, text: str) -> tuple[int, Path, FakeModels]:
    folder, registry = setup_bill(tmp_path)
    models = FakeModels(text)
    log_path = tmp_path / "llm.jsonl"

    def factory(s: Settings, log: InteractionLog) -> GeminiClient:
        return GeminiClient(s, log, SimpleNamespace(models=models))

    code = poc.main(
        ["--send"], folder=folder, config_path=registry, log_path=log_path,
        settings_loader=settings, client_factory=factory,
    )  # fmt: skip
    return code, log_path, models


def test_dry_run_passes_the_gate_and_touches_neither_settings_nor_client(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder, registry = setup_bill(tmp_path)
    code = poc.main(
        [], folder=folder, config_path=registry, log_path=tmp_path / "llm.jsonl",
        settings_loader=Boom(), client_factory=Boom(),
    )  # fmt: skip
    out = capsys.readouterr().out
    assert code == 0 and "gate passed: RedactedImage for KESC_0004" in out
    assert "masked regions: 1" in out and "dry run: no request made" in out
    assert "image to send: 80x60 PNG" in out and "extraction-v1" in out
    assert not (tmp_path / "llm.jsonl").exists()


def test_an_unapproved_entry_blocks_before_any_client_or_settings(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder, registry = setup_bill(tmp_path, approved=False)
    code = poc.main(
        ["--send"], folder=folder, config_path=registry, log_path=tmp_path / "l.jsonl",
        settings_loader=Boom(), client_factory=Boom(),
    )  # fmt: skip
    assert code == 1 and "BLOCKED" in capsys.readouterr().err


def test_a_changed_image_blocks(tmp_path: Path) -> None:
    folder, registry = setup_bill(tmp_path)
    Image.new("RGB", SIZE, (1, 1, 1)).save(folder / "KESC_0004.png")
    code = poc.main(["--send"], folder=folder, config_path=registry, client_factory=Boom())
    assert code == 1


def test_only_kesc_0004_is_allowed(tmp_path: Path) -> None:
    folder, registry = setup_bill(tmp_path, name="KESC_0008")
    assert poc.main([], folder=folder, config_path=registry, client_factory=Boom()) == 1


def test_a_successful_request_validates_and_logs_one_record(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, log_path, models = run_send(tmp_path, make_bill(provider="KE").model_dump_json())
    out = capsys.readouterr().out
    assert code == 0 and models.calls == 1
    assert "strict validation passed: provider KE" in out
    records = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()]
    assert len(records) == 1 and records[0]["kind"] == "poc" and records[0]["outcome"] == "ok"
    assert records[0]["bill_id"] == "KESC_0004" and KEY not in log_path.read_text(encoding="utf-8")


def test_an_invalid_response_is_logged_with_paths_and_types_only(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bad = json.loads(make_bill().model_dump_json())
    bad["units_consumed"] = "SECRET-123"
    bad["tariff"] = 5
    code, log_path, _ = run_send(tmp_path, json.dumps(bad))
    err = capsys.readouterr().err
    assert code == 2 and "VALIDATION FAILED" in err and "SECRET-123" not in err
    records = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()]
    assert [r["outcome"] for r in records] == ["ok", "validation_failed"]
    errors = records[1]["validation_errors"]
    assert {e["path"] for e in errors} >= {"units_consumed", "tariff"}
    assert all(set(e) == {"path", "type"} for e in errors)
    assert "SECRET-123" not in json.dumps(records[1])  # only the raw attempt record holds the text
    assert records[1]["parent_record_id"] == records[0]["record_id"]


def test_non_json_is_a_validation_failure_not_a_crash(tmp_path: Path) -> None:
    code, _, _ = run_send(tmp_path, "not json at all")
    assert code == 2


def test_summary_and_error_helpers_hold_no_values() -> None:
    bill: ExtractedBill = make_bill(provider="IESCO", units_consumed="123456")
    assert "123456" not in poc.summarize(bill)
    with pytest.raises(ValidationError) as info:
        ExtractedBill.model_validate({"provider": "XX", "tariff": "SECRET"})
    assert all(set(e) == {"path", "type"} for e in poc.validation_errors(info.value))
    assert "SECRET" not in json.dumps(poc.validation_errors(info.value))


def test_the_runner_defaults_point_at_the_documented_training_folder() -> None:
    assert poc.BILLS_DIR == CHALLENGE_DIR / "train" / "bills"
    assert poc.BILL_ID == "KESC_0004"
