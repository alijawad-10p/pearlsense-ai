"""Evaluation tests (SPEC §18.4): scoring outcomes, structured fields, exclusions, reports and
cache replay. Synthetic bills only; the Gemini SDK is a script and no network is used."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from factories import charge, fuel, hist, make_bill, reg, tax, tier
from support import ScriptedModels, bills_folder, reply

import evaluate
import ground_truth
import imaging
import redaction
from cache import canonical_json, sha256_hex
from config import Settings
from evaluate import (
    EXCLUSIONS,
    PINNED_MODEL,
    EvaluationError,
    Exclusion,
    Outcome,
    Slot,
    apply_exclusions,
    line_outcomes,
    outcome_of,
    score_bill,
    tally,
)
from extractor import PROMPTS_DIR, Extractor
from gemini_client import GeminiClient, load_prompt
from interaction_log import InteractionLog
from schemas import ExtractedBill

D = Decimal


def outcomes(slots: list[Slot], path: str, bill_id: str = "B") -> list[str]:
    return [s.outcome for s in slots if s.path == path and s.bill_id == bill_id]


def only_wrong(slots: list[Slot]) -> list[tuple[str, str]]:
    bad = ("correct", "correct_null")
    return [(s.path, s.outcome) for s in slots if s.outcome not in bad]


# ------------------------------------------------------------------ outcomes


def test_the_five_outcomes_and_decimal_equality() -> None:
    assert outcome_of(D("5"), D("5")) == "correct"
    assert outcome_of(D("1678.5"), D("1678.50")) == "correct"
    assert outcome_of(None, None) == "correct_null"
    assert outcome_of(D("5"), None) == "missed"
    assert outcome_of(D("5"), D("6")) == "wrong"
    assert outcome_of(None, D("6")) == "invented"
    assert outcome_of("2026-09", "2026-09") == "correct" and outcome_of("A", "a") == "wrong"


def test_lines_match_as_a_multiset_of_type_and_amount() -> None:
    gt = [("energy", D("10")), ("energy", D("10")), ("fixed", D("5"))]
    shuffled = [("fixed", D("5")), ("energy", D("10")), ("energy", D("10"))]
    assert sorted(line_outcomes(gt, shuffled)) == [
        ("energy", "correct"), ("energy", "correct"), ("fixed", "correct"),
    ]  # fmt: skip
    assert line_outcomes(gt, [("energy", D("10")), ("fixed", D("5"))]) == [
        ("energy", "correct"), ("fixed", "correct"), ("energy", "missed"),
    ]  # fmt: skip


def test_an_unmatched_line_pairs_with_the_same_type_as_wrong_else_missed() -> None:
    assert line_outcomes([("energy", D("10"))], [("energy", D("11"))]) == [("energy", "wrong")]
    assert line_outcomes([("energy", D("10"))], [("fixed", D("10"))]) == [
        ("energy", "missed"), ("fixed", "invented"),
    ]  # fmt: skip
    assert line_outcomes([], [("tax", D("1"))]) == [("tax", "invented")]
    assert line_outcomes([("energy", D("1"))], []) == [("energy", "missed")]


def test_two_empty_lists_are_one_correct_null() -> None:
    assert line_outcomes([], []) == [("", "correct_null")]


# ------------------------------------------------------------------ Level 1


def test_level1_has_sixteen_scalars_and_scores_identical_bills_correct() -> None:
    bill = make_bill(provider="KE", units_consumed="10", charges=[charge("energy", "5")])
    slots = [s for s in score_bill("B", bill, bill) if s.level == "level1"]
    scalars = [
        s for s in slots if "[" not in s.path and s.path not in ("level1.charges", "level1.taxes")
    ]
    assert len(scalars) == 16
    assert only_wrong(slots) == []


def test_the_raw_extracted_provider_is_scored_not_the_overridden_one() -> None:
    truth, pred = make_bill(provider="IESCO"), make_bill(provider="LESCO")
    assert outcomes(score_bill("B", truth, pred), "level1.provider") == ["wrong"]


def test_disco_charges_come_from_the_a1_mapping_of_printed_totals() -> None:
    totals = {
        "total_electricity_charges": "100",
        "subsidies": "30",
        "net_electricity_charges": "70",
    }
    truth = make_bill(provider="IESCO", totals=totals, total_taxes="9")
    pred = make_bill(
        provider="IESCO", totals={**totals, "subsidies": "31"}, total_taxes="9"
    )  # fmt: skip
    slots = score_bill("B", truth, pred)
    assert outcomes(slots, "level1.charges[energy]") == ["correct"]
    assert outcomes(slots, "level1.charges[subsidy]") == ["wrong"]
    assert outcomes(slots, "level1.total_taxes") == ["correct"]


def test_ke_charge_and_tax_lines_score_by_type_and_amount() -> None:
    truth = make_bill(provider="KE", charges=[charge("energy", "5")], taxes=[tax("gst", "2")])
    pred = make_bill(provider="KE", charges=[charge("energy", "5"), charge("fixed", "1")])
    slots = score_bill("B", truth, pred)
    assert outcomes(slots, "level1.charges[energy]") == ["correct"]
    assert outcomes(slots, "level1.charges[fixed]") == ["invented"]
    assert outcomes(slots, "level1.taxes[gst]") == ["missed"]


# ------------------------------------------------------------------ extension fields


def disco_history(**changes: Any) -> list[dict[str, Any]]:
    rows = [hist("Sep 25", "20", "215", payment_cell="amount", payment="215"), hist("Oct 25", "30")]
    rows[0] |= changes
    return rows


def test_history_is_scored_per_month_key_with_five_fields_for_disco() -> None:
    truth = make_bill(provider="IESCO", history=disco_history())
    pred = make_bill(provider="IESCO", history=disco_history(payment="216", status="EX"))
    slots = score_bill("B", truth, pred)
    assert outcomes(slots, "history[2025-09].units") == ["correct"]
    assert outcomes(slots, "history[2025-09].payment") == ["wrong"]
    assert outcomes(slots, "history[2025-09].status") == ["invented"]
    assert outcomes(slots, "history[2025-10].payment_cell") == ["correct"]
    assert len([s for s in slots if s.path.startswith("history[2025-09].")]) == 5


def test_a_missing_predicted_row_is_missed_and_an_extra_row_only_invents_values() -> None:
    truth = make_bill(provider="IESCO", history=[hist("Sep 25", "20", "215"), hist("Oct 25", "30")])
    pred = make_bill(provider="IESCO", history=[hist("Oct 25", "30"), hist("Nov 25", "40")])
    slots = score_bill("B", truth, pred)
    assert outcomes(slots, "history[2025-09].units") == ["missed"]
    assert outcomes(slots, "history[2025-09].payment_cell") == ["missed"]
    assert outcomes(slots, "history[2025-09].payment") == ["correct_null"]
    assert outcomes(slots, "history[2025-11].units") == ["invented"]
    assert outcomes(slots, "history[2025-11].payment_cell") == ["invented"]
    assert outcomes(slots, "history[2025-11].bill") == []  # a null predicted value is not a slot


def test_ke_bars_score_units_bill_and_status_only_and_payments_come_from_payment_history() -> None:
    bars = [hist("Jul", "10"), hist("Aug", "20"), hist("Sep", "30")]
    pays = [{"label": "08/26", "billed": "100", "paid_on": "2026-08-10", "payment": "100"}]
    truth = make_bill(provider="KE", history=bars, payment_history=pays)
    wrong = [{**pays[0], "payment": "99"}]
    pred = make_bill(provider="KE", history=bars, payment_history=wrong)
    slots = score_bill("B", truth, pred)
    assert not [
        s
        for s in slots
        if s.path.endswith((".payment_cell", ".payment")) and s.path.startswith("history")
    ]
    assert outcomes(slots, "history[2026-07].units") == ["correct"]
    assert outcomes(slots, "payment_history[2026-08].payment") == ["wrong"]
    assert outcomes(slots, "payment_history[2026-08].paid_on") == ["correct"]


def test_registers_fuel_tiers_and_totals() -> None:
    truth = make_bill(
        provider="KE", registers=[reg(label="A", previous="1", current="3", units="2")],
        fuel_adjustment=fuel(reference_month="2026-07", reference_units="10", source="urdu_note"),
        late_tiers=[tier("until", date_to="2026-10-12", surcharge="5", payable="105")],
        totals={"total_fpa": "7"},
    )  # fmt: skip
    pred = make_bill(
        provider="KE", registers=[reg(label="Z", previous="1", current="3", units="3")],
        fuel_adjustment=None,
        late_tiers=[tier("after", date_from="2026-10-12", payable="9")],
        totals={"total_fpa": "7"},
    )  # fmt: skip
    slots = score_bill("B", truth, pred)
    assert outcomes(slots, "registers[0].previous") == ["correct"]
    assert outcomes(slots, "registers[0].units") == ["wrong"]
    assert outcomes(slots, "registers[0].multiplier") == ["correct_null"]
    assert outcomes(slots, "fuel_adjustment.reference_month") == ["missed"]
    assert outcomes(slots, "fuel_adjustment.rate") == ["correct_null"]
    assert outcomes(slots, "late_tiers[until].payable") == ["missed"]
    assert outcomes(slots, "late_tiers[after].payable") == ["invented"]
    assert outcomes(slots, "printed_totals.total_fpa") == ["correct"]
    assert len([s for s in slots if s.path.startswith("printed_totals.")]) == 19


def test_an_extra_predicted_register_only_invents_non_null_fields() -> None:
    truth = make_bill(provider="KE", registers=[reg(previous="1")])
    pred = make_bill(provider="KE", registers=[reg(previous="1"), reg(previous="5", units="2")])
    slots = score_bill("B", truth, pred)
    assert outcomes(slots, "registers[1].previous") == ["invented"]
    assert outcomes(slots, "registers[1].units") == ["invented"]
    assert outcomes(slots, "registers[1].current") == []


def test_net_metering_evidence_is_scored_as_a_set() -> None:
    def slots_for(truth: list[str], pred: list[str]) -> list[Slot]:
        return score_bill(
            "B",
            make_bill(provider="KE", net_metering_evidence=truth),
            make_bill(provider="KE", net_metering_evidence=pred),
        )

    both_empty = slots_for([], [])
    assert outcomes(both_empty, "net_metering_evidence") == ["correct_null"]
    mixed = slots_for(
        ["customer_type_nm", "net_metering_label"], ["net_metering_label", "credit_cr_amount"]
    )
    assert outcomes(mixed, "net_metering_evidence[customer_type_nm]") == ["missed"]
    assert outcomes(mixed, "net_metering_evidence[net_metering_label]") == ["correct"]
    assert outcomes(mixed, "net_metering_evidence[credit_cr_amount]") == ["invented"]
    assert outcomes(mixed, "net_metering_evidence") == []


def test_free_text_labels_and_notes_are_not_scored() -> None:
    truth = make_bill(
        provider="KE", registers=[reg(label="Energy", units="1")],
        charges=[charge("energy", "5", "Fixed Charges")], notes=["low_resolution"],
    )  # fmt: skip
    pred = make_bill(
        provider="KE", registers=[reg(label="Something else", units="1")],
        charges=[charge("energy", "5", "Other words")], notes=["image_tilted", "area_redacted"],
    )  # fmt: skip
    assert only_wrong(score_bill("B", truth, pred)) == []


# ------------------------------------------------------------------ exclusions and tallies


def test_an_exclusion_removes_exactly_its_slot_and_a_stale_one_raises() -> None:
    truth = make_bill(provider="IESCO", history=[hist("Sep 25", "20", None)])
    pred = make_bill(provider="IESCO", history=[hist("Sep 25", "20", "99")])
    slots = score_bill("B", truth, pred)
    assert outcomes(slots, "history[2025-09].bill") == ["invented"]
    skip = Exclusion("B", "history[2025-09].bill", "uncertain")
    kept, applied = apply_exclusions(slots, [skip], ["B"])
    assert len(kept) == len(slots) - 1 and applied == [skip]
    assert outcomes(kept, "history[2025-09].bill") == []
    with pytest.raises(EvaluationError, match="matches no scored slot"):
        apply_exclusions(slots, [Exclusion("B", "history[2025-01].bill", "x")], ["B"])
    assert apply_exclusions(slots, [Exclusion("OTHER", "nothing", "x")], ["B"])[1] == []


def test_the_documented_exclusions_are_null_slots_of_the_committed_ground_truth() -> None:
    directory = Path(__file__).parent / "ground_truth" / "train"
    truth, _ = evaluate.load_ground_truth(directory)
    assert {e.bill_id for e in EXCLUSIONS} == {"IESCO_0004", "LESCO_0005", "LESCO_0006"}
    for e in EXCLUSIONS:
        same = [
            s for s in score_bill(e.bill_id, truth[e.bill_id], truth[e.bill_id]) if s.path == e.path
        ]
        assert [s.outcome for s in same] == ["correct_null"], e
        assert e.reason


def test_accuracy_follows_the_formula_and_value_recall_is_separate() -> None:
    names: list[Outcome] = ["correct", "correct", "correct_null", "missed", "wrong", "invented"]
    slots = [Slot("B", f"p{i}", "history", "extension", o) for i, o in enumerate(names)]
    t = tally(slots)
    assert (t["correct"], t["correct_null"], t["missed"], t["wrong"], t["invented"]) == (
        2,
        1,
        1,
        1,
        1,
    )
    assert t["slots"] == 6 and t["accuracy"] == round(3 / 6, 4)
    assert t["value_recall"] == round(2 / 4, 4)  # correct / (correct + missed + wrong)
    empty = tally([])
    assert empty["accuracy"] is None and empty["value_recall"] is None


# ------------------------------------------------------------------ reports


CANARY = "98765.4321"


def two_bills() -> tuple[dict[str, ExtractedBill], dict[str, ExtractedBill]]:
    truth = {
        "IESCO_0004": make_bill(
            provider="IESCO", current_bill=CANARY, history=[hist("Sep 25", "20")]
        ),
        "KESC_0004": make_bill(provider="KE", charges=[charge("energy", CANARY)]),
    }
    pred = {
        "IESCO_0004": make_bill(provider="IESCO", current_bill="1", history=[hist("Sep 25", "21")]),
        "KESC_0004": make_bill(provider="KE", charges=[charge("energy", CANARY)]),
    }
    return truth, pred


def section() -> dict[str, Any]:
    truth, pred = two_bills()
    slots = [s for b in truth for s in score_bill(b, truth[b], pred[b])]
    return evaluate.scoring_section(slots, [])


def test_the_scoring_section_is_deterministic_and_has_every_breakdown() -> None:
    assert json.dumps(section()) == json.dumps(section())
    summary = section()["summary"]
    assert set(summary) == {
        "overall",
        "level1",
        "extension",
        "by_utility",
        "by_group",
        "by_bill",
        "by_path",
    }
    assert set(summary["by_utility"]) == {"IESCO", "KE"}
    assert {"identity and dates", "history", "totals and payables"} <= set(summary["by_group"])
    assert summary["overall"]["slots"] == summary["level1"]["slots"] + summary["extension"]["slots"]
    assert "level1.current_bill" in summary["by_path"]


def make_report(run_id: str = "run-1") -> dict[str, Any]:
    settings = Settings("google", PINNED_MODEL, "AIza" + "k" * 35, 3072, "")
    bills = [{"bill_id": "IESCO_0004", "cache_hit": True, "interaction_record_id": "r1",
              "original_record_id": "o1", "bill_request_id": "q1"}]  # fmt: skip
    return evaluate.build_report(run_id, settings, section(), bills, {"IESCO_0004": "ab" * 32}, 0)


def test_reports_carry_provenance_and_no_bill_values(tmp_path: Path) -> None:
    report = make_report()
    assert report["run_id"] == "run-1" and report["model"] == PINNED_MODEL
    assert report["requests_made"] == 0 and report["mode"] == "cache replay"
    assert {p["name"] for p in report["prompts"]} == {"extraction", "schema_repair"}
    assert len(report["response_schema_sha256"]) == 64 and "git_dirty" in report
    assert report["scoring_sha256"] == sha256_hex(canonical_json(report["scoring"]))
    assert report["scoring_sha256"] == make_report("run-2")["scoring_sha256"]
    json_path, md_path = evaluate.write_reports(report, tmp_path / "reports")
    for text in (json_path.read_text(encoding="utf-8"), md_path.read_text(encoding="utf-8")):
        assert CANARY not in text and "run-1" in text
    markdown = md_path.read_text(encoding="utf-8")
    assert "## By field group" in markdown and "`level1.current_bill`" in markdown
    assert "`o1`" in markdown and "value recall" in markdown
    assert evaluate.render_markdown(report) == markdown


def test_a_report_is_never_overwritten(tmp_path: Path) -> None:
    evaluate.write_reports(make_report(), tmp_path)
    with pytest.raises(FileExistsError):
        evaluate.write_reports(make_report(), tmp_path)


# ------------------------------------------------------------------ ground truth


def write_truth(
    folder: Path, bill: ExtractedBill, ids: tuple[str, ...] = ground_truth.TRAIN_BILL_IDS
) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for bill_id in ids:
        provider = {"IESCO": "IESCO", "KESC": "KE", "LESCO": "LESCO"}[bill_id.split("_")[0]]
        data = json.loads(bill.model_dump_json())
        data["provider"] = provider
        (folder / f"{bill_id}.json").write_text(json.dumps(data), encoding="utf-8")


def test_invalid_or_incomplete_ground_truth_stops_before_anything_runs(tmp_path: Path) -> None:
    with pytest.raises(EvaluationError, match="not valid"):
        evaluate.load_ground_truth(tmp_path)  # no files
    ground_truth.write_templates(tmp_path / "drafts")
    with pytest.raises(EvaluationError, match="incomplete draft"):
        evaluate.load_ground_truth(tmp_path / "drafts")
    write_truth(tmp_path / "ok", make_bill())
    loaded, hashes = evaluate.load_ground_truth(tmp_path / "ok")
    assert sorted(loaded) == sorted(ground_truth.TRAIN_BILL_IDS)
    assert all(len(h) == 64 for h in hashes.values())


# ------------------------------------------------------------------ cache replay


def pinned_settings() -> Settings:
    return Settings("google", PINNED_MODEL, "AIza" + "k" * 35, 3072, "")


def real_extractor(tmp_path: Path, models: ScriptedModels) -> tuple[Extractor, Path]:
    """An extractor over the scripted SDK with the real prompts and the test cache folder."""
    log_path = tmp_path / "llm.jsonl"
    log = InteractionLog(log_path, secrets=["AIza" + "k" * 35])
    client = GeminiClient(pinned_settings(), log, SimpleNamespace(models=models))
    ex = Extractor(
        client, log,
        load_prompt(PROMPTS_DIR / "extraction.md"), load_prompt(PROMPTS_DIR / "schema_repair.md"),
        cache_dir=tmp_path / "cache",
    )  # fmt: skip
    return ex, log_path


def populate(
    tmp_path: Path, ids: tuple[str, ...], bill_json: str
) -> tuple[Path, Path, dict[str, str]]:
    """Fresh-extract ``ids`` once into the test cache; returns folder, registry, record IDs."""
    folder, config = bills_folder(tmp_path, ground_truth.TRAIN_BILL_IDS)
    registry = tmp_path / "redaction.json"
    redaction.save_config(config, registry)
    ex, _ = real_extractor(tmp_path, ScriptedModels(*[reply(bill_json) for _ in ids]))

    records: dict[str, str] = {}
    for bill_id in ids:
        image, digest = imaging.load_image(next(folder.glob(f"{bill_id}.*")))
        redacted = redaction.redact(image, digest, bill_id, config)
        records[bill_id] = ex.extract(redacted, digest).record_id
    return folder, registry, records


def run_replay(tmp_path: Path, folder: Path, registry: Path, **kw: Any) -> Any:
    return evaluate.evaluate_replay(
        tmp_path / "gt", folder, tmp_path / "reports", settings=pinned_settings(),
        redaction_path=registry, log=InteractionLog(tmp_path / "replay.jsonl"),
        cache_dir=tmp_path / "cache", exclusions=(), **kw,
    )  # fmt: skip


def test_cache_replay_scores_the_cached_predictions_with_original_record_ids(
    tmp_path: Path,
) -> None:
    bill = make_bill(provider="IESCO", units_consumed="10")
    ids = ground_truth.TRAIN_BILL_IDS
    # Provider differs per utility: cache a provider-correct response for each bill.
    folder, config = bills_folder(tmp_path, ids)
    registry = tmp_path / "redaction.json"
    redaction.save_config(config, registry)
    write_truth(tmp_path / "gt", bill)
    scripted = []
    for bill_id in ids:
        provider = {"IESCO": "IESCO", "KESC": "KE", "LESCO": "LESCO"}[bill_id.split("_")[0]]
        scripted.append(reply(make_bill(provider=provider, units_consumed="10").model_dump_json()))
    models = ScriptedModels(*scripted)
    ex, _ = real_extractor(tmp_path, models)

    originals: dict[str, str] = {}
    for bill_id in ids:
        image, digest = imaging.load_image(next(folder.glob(f"{bill_id}.*")))
        originals[bill_id] = ex.extract(
            redaction.redact(image, digest, bill_id, config), digest
        ).record_id
    assert len(models.calls) == 5

    report, (json_path, md_path) = run_replay(tmp_path, folder, registry)

    assert len(models.calls) == 5  # replay sent nothing
    assert report["requests_made"] == 0 and report["bills_evaluated"] == 5
    assert {b["bill_id"]: b["original_record_id"] for b in report["bills"]} == originals
    assert all(
        b["cache_hit"] and b["interaction_record_id"] != b["original_record_id"]
        for b in report["bills"]
    )
    assert report["scoring"]["summary"]["overall"]["accuracy"] == 1.0
    assert report["scoring"]["not_correct"] == []
    assert json.loads(json_path.read_text(encoding="utf-8"))["run_id"] == report["run_id"]
    assert md_path.exists()
    replay_log = (tmp_path / "replay.jsonl").read_text(encoding="utf-8").splitlines()
    assert {json.loads(line)["kind"] for line in replay_log} == {"cache_hit"}


def test_a_missing_cache_entry_stops_the_run_with_no_request_and_no_report(tmp_path: Path) -> None:
    ids = ground_truth.TRAIN_BILL_IDS
    folder, registry, _ = populate(tmp_path, ids[:3], make_bill(provider="IESCO").model_dump_json())
    write_truth(tmp_path / "gt", make_bill())
    models = ScriptedModels()
    with pytest.raises(EvaluationError):
        run_replay(tmp_path, folder, registry)
    assert not (tmp_path / "reports").exists() or not list((tmp_path / "reports").iterdir())
    assert models.calls == []


def test_replay_refuses_another_model_and_bad_ground_truth(tmp_path: Path) -> None:
    folder, registry, _ = populate(tmp_path, (), make_bill().model_dump_json())
    with pytest.raises(EvaluationError, match="not valid"):
        run_replay(tmp_path, folder, registry)  # no ground-truth files yet
    write_truth(tmp_path / "gt", make_bill())
    other = Settings("google", "some-other-model", "AIza" + "k" * 35, 3072, "")
    with pytest.raises(EvaluationError, match="pinned"):
        evaluate.evaluate_replay(
            tmp_path / "gt", folder, tmp_path / "reports", settings=other,
            redaction_path=registry, cache_dir=tmp_path / "cache", exclusions=(),
        )  # fmt: skip


def test_the_replay_client_blocks_every_request(tmp_path: Path) -> None:
    from config import ModelError

    client = evaluate.ReplayOnlyClient(pinned_settings(), InteractionLog(tmp_path / "x.jsonl"))
    with pytest.raises(ModelError, match="no request is made"):
        client.generate(None, None, {}, kind="extraction")
    assert client.blocked == 1


def test_the_command_line_accepts_only_the_pinned_single_run(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert evaluate.main(["--runs", "2"]) == 1
    assert evaluate.main(["--model", "another-model"]) == 1
    assert "deferred" in capsys.readouterr().err
