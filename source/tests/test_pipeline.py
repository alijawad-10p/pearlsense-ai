"""Pipeline tests (SPEC §5.1, §13.2, §13.4): gate, provider rule, Level 1, failures. No network."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from factories import make_bill
from support import ScriptedModels, bills_folder, client_error, make_extractor, reply

import level1
from checks import expected_provider
from config import RedactionError, TemplateError
from pipeline import BillResult, process_bill, process_folder
from schemas import Level1Bill

IESCO = make_bill(provider="IESCO").model_dump_json()
KE = make_bill(provider="KE").model_dump_json()
LEVEL1_KEYS = list(Level1Bill.model_fields)


def kinds(log: Path) -> list[str]:
    return [json.loads(line)["kind"] for line in log.read_text(encoding="utf-8").splitlines()]


def test_expected_provider_follows_the_file_name() -> None:
    assert [expected_provider(b) for b in ("KESC_0004", "LESCO_0001", "IESCO_9", "X_1")] == [
        "KE", "LESCO", "IESCO", None,
    ]  # fmt: skip


def test_a_bill_is_extracted_normalized_checked_and_projected(tmp_path: Path) -> None:
    folder, config = bills_folder(tmp_path, ("IESCO_0001",))
    ex, _ = make_extractor(tmp_path, ScriptedModels(reply(IESCO)))
    result = process_bill(folder / "IESCO_0001.png", "IESCO_0001", extractor=ex, config=config)
    assert result.status == "ok" and result.provider_status == "matched"
    assert result.extracted is not None and result.normalized is not None
    assert result.checks and result.redaction is not None and result.redaction.mask_count == 1
    assert result.level1 == level1.project(result.extracted, "IESCO")
    assert list(result.level1.to_dict()) == LEVEL1_KEYS and len(LEVEL1_KEYS) == 18


def test_the_gate_blocks_an_unapproved_image_before_any_request(tmp_path: Path) -> None:
    folder, config = bills_folder(tmp_path, (), ("IESCO_0001",))
    models = ScriptedModels()
    ex, log = make_extractor(tmp_path, models)
    with pytest.raises(RedactionError):
        process_bill(folder / "IESCO_0001.png", "IESCO_0001", extractor=ex, config=config)
    assert models.calls == [] and not log.exists()


def test_a_provider_mismatch_gets_one_fresh_extraction_that_bypasses_the_cache(
    tmp_path: Path,
) -> None:
    folder, config = bills_folder(tmp_path, ("KESC_0001",))
    models = ScriptedModels(reply(IESCO), reply(KE))
    ex, log = make_extractor(tmp_path, models)
    result = process_bill(folder / "KESC_0001.png", "KESC_0001", extractor=ex, config=config)
    assert result.status == "ok" and result.reextracted and len(models.calls) == 2
    assert result.extracted is not None and result.extracted.provider == "KE"
    assert kinds(log) == ["extraction", "provider_reextraction"]


def test_a_persistent_mismatch_keeps_the_expected_provider_and_is_flagged(tmp_path: Path) -> None:
    folder, config = bills_folder(tmp_path, ("KESC_0001",))
    models = ScriptedModels(reply(IESCO), reply(IESCO))
    ex, _ = make_extractor(tmp_path, models)
    result = process_bill(folder / "KESC_0001.png", "KESC_0001", extractor=ex, config=config)
    assert result.status == "provider_mismatch" and result.provider_status == "provider_mismatch"
    assert result.level1.provider == "KE" and result.extracted is not None
    assert result.extracted.provider == "IESCO" and len(models.calls) == 2


def test_an_unrecognized_name_uses_the_extracted_provider(tmp_path: Path) -> None:
    folder, config = bills_folder(tmp_path, ("UPLOAD_1",))
    ex, _ = make_extractor(tmp_path, ScriptedModels(reply(IESCO)))
    result = process_bill(folder / "UPLOAD_1.png", "UPLOAD_1", extractor=ex, config=config)
    assert result.provider_status == "not_cross_checked" and result.level1.provider == "IESCO"


def test_a_repair_is_reported_on_the_result(tmp_path: Path) -> None:
    folder, config = bills_folder(tmp_path, ("IESCO_0001",))
    ex, _ = make_extractor(tmp_path, ScriptedModels(reply("{}"), reply(IESCO)))
    result = process_bill(folder / "IESCO_0001.png", "IESCO_0001", extractor=ex, config=config)
    assert result.repaired and result.status == "ok"


def test_a_folder_continues_past_failed_bills(tmp_path: Path) -> None:
    folder, config = bills_folder(tmp_path, ("IESCO_0001", "LESCO_0002"), ("IESCO_0003",))
    models = ScriptedModels(reply(IESCO), client_error())
    ex, _ = make_extractor(tmp_path, models)
    seen: list[tuple[int, int, str]] = []
    results = process_folder(
        folder, extractor=ex, config=config,
        progress=lambda n, total, r: seen.append((n, total, r.bill_id)),
    )  # fmt: skip
    assert [(r.bill_id, r.status) for r in results] == [
        ("IESCO_0001", "ok"), ("IESCO_0003", "failed"), ("LESCO_0002", "failed"),
    ]  # fmt: skip
    assert seen == [(1, 3, "IESCO_0001"), (2, 3, "IESCO_0003"), (3, 3, "LESCO_0002")]
    assert "not reviewed" in results[1].error and results[2].error.startswith("ClientError")
    assert len(models.calls) == 2  # the unapproved bill made no request


def test_a_failed_bill_has_all_eighteen_keys_null_and_a_provider_from_its_name(
    tmp_path: Path,
) -> None:
    folder, config = bills_folder(tmp_path, (), ("LESCO_0002",))
    ex, _ = make_extractor(tmp_path, ScriptedModels())
    (failed,) = process_folder(folder, extractor=ex, config=config)
    data = failed.level1.to_dict()
    assert list(data) == LEVEL1_KEYS and data["provider"] == "LESCO"
    assert data["charges"] == [] and data["taxes"] == []
    assert all(v is None for k, v in data.items() if k not in ("provider", "charges", "taxes"))
    assert failed.extracted is None and failed.normalized is None


def test_a_folder_run_can_select_bills_and_paces_requests(tmp_path: Path) -> None:
    folder, config = bills_folder(tmp_path, ("IESCO_0001", "IESCO_0002", "IESCO_0003"))
    ex, _ = make_extractor(tmp_path, ScriptedModels(reply(IESCO), reply(IESCO)))
    pauses: list[float] = []
    results = process_folder(
        folder, extractor=ex, config=config, bill_ids=["IESCO_0003", "IESCO_0001"],
        pace_seconds=4.5, sleep=pauses.append,
    )  # fmt: skip
    assert [r.bill_id for r in results] == ["IESCO_0003", "IESCO_0001"] and pauses == [4.5]


def test_a_missing_folder_or_image_stops_before_any_work(tmp_path: Path) -> None:
    folder, config = bills_folder(tmp_path, ("IESCO_0001",))
    models = ScriptedModels()
    ex, _ = make_extractor(tmp_path, models)
    with pytest.raises(TemplateError, match="no image"):
        process_folder(folder, extractor=ex, config=config, bill_ids=["IESCO_0009"])
    with pytest.raises(TemplateError, match="folder"):
        process_folder(tmp_path / "nope", extractor=ex, config=config)
    assert models.calls == []


def test_results_hold_no_extracted_text_in_their_repr(tmp_path: Path) -> None:
    folder, config = bills_folder(tmp_path, ("IESCO_0001",))
    ex, _ = make_extractor(
        tmp_path, ScriptedModels(reply(make_bill(tariff="SECRET-T").model_dump_json()))
    )
    (result,) = process_folder(folder, extractor=ex, config=config)
    assert isinstance(result, BillResult) and "SECRET-T" not in repr(result)


def test_results_carry_the_twelve_deterministic_answers(tmp_path: Path) -> None:
    folder, config = bills_folder(tmp_path, ("IESCO_0001",), ("IESCO_0002",))
    ex, _ = make_extractor(tmp_path, ScriptedModels(reply(IESCO)))
    ok, failed = process_folder(folder, extractor=ex, config=config)
    assert list(ok.answers) == [f"Q{n}" for n in range(1, 13)]
    assert all(text.strip() for text in ok.answers.values())
    assert set(failed.answers.values()) == {
        "The bill couldn't be read reliably, so this question can't be answered."
    }
