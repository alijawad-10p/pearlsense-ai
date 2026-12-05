"""Ground-truth evaluation (SPEC §18.4): score predictions against the training ground truth.

    python evaluate.py --gt tests/ground_truth/train

The baseline is a **cache replay**: the five training bills go through the redaction gate and the
extractor's cache, and a client that refuses to send anything stands in for Gemini. A bill with
no valid cache entry stops the run; nothing is requested and nothing is scored from another
source. Fresh runs (``--runs`` above 1) and other models are deferred.

Scoring (pure functions, no I/O) follows §18.4. Every slot gets one of five outcomes: correct,
correct null, missed, wrong or invented. Level 1 is scored on the projection of both sides
(``level1.project``), with the raw extracted ``provider``. The extension fields are scored on the
``ExtractedBill`` itself, are reported separately and exclude free text (labels and notes):

- registers, matched by position (previous, current, units, multiplier);
- history, per month key: units, bill, payment cell, payment and status (KE bars have no payment
  column, so only units, bill and status), and KE ``payment_history`` per month;
- fuel adjustment, late tiers (per window), printed totals, customer type;
- net-metering evidence, as a set.

Accuracy is the §18.4 formula: (correct + correct null) / (ground-truth slots + invented extras),
which is the sum of the five counts, always printed next to them. Value-only recall is reported
separately: correct / (correct + missed + wrong).

Reports hold outcomes by field path, never a bill value.
"""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal

from pydantic import ValidationError

import imaging
import redaction
from cache import canonical_json, sha256_hex
from checks import expected_provider
from config import (
    CACHE_DIR,
    DEFAULT_MODEL,
    REDACTION_CONFIG_PATH,
    REPO_ROOT,
    SOURCE_DIR,
    ConfigError,
    ExtractionError,
    ImageError,
    ModelError,
    PearlSenseError,
    RedactionError,
    Settings,
    load_settings,
)
from extractor import PROMPTS_DIR, Extractor, _require_written
from gemini_client import GeminiClient, GenerationResult, _git_state, load_prompt
from ground_truth import TRAIN_BILL_IDS, validate_directory
from interaction_log import InteractionLog, utc_now
from level1 import project
from normalize import _history_keys, parse_month_label
from schemas import ExtractedBill, gemini_response_schema

PINNED_MODEL = DEFAULT_MODEL
DEFAULT_GT = SOURCE_DIR / "tests" / "ground_truth" / "train"
DEFAULT_BILLS = SOURCE_DIR / "data" / "challenge" / "train" / "bills"
DEFAULT_OUT = SOURCE_DIR / "eval" / "reports"

Outcome = Literal["correct", "correct_null", "missed", "wrong", "invented"]
OUTCOMES: tuple[Outcome, ...] = ("correct", "correct_null", "missed", "wrong", "invented")
Level = Literal["level1", "extension"]
Value = Decimal | date | str | None

GROUPS = (
    "identity and dates",
    "readings",
    "charges",
    "taxes",
    "totals and payables",
    "history",
    "fuel adjustment",
    "late tiers",
)


class EvaluationError(PearlSenseError):
    """The evaluation cannot run or cannot be trusted (invalid ground truth, cache miss...)."""


@dataclass(frozen=True)
class Slot:
    """One scored slot: where it is and what happened. Never holds a value."""

    bill_id: str
    path: str
    group: str
    level: Level
    outcome: Outcome


@dataclass(frozen=True)
class Exclusion:
    """A ground-truth slot left out of scoring, with the reason (no values)."""

    bill_id: str
    path: str
    reason: str


#: Ground-truth slots excluded from scoring because Ali marked the printed value uncertain, so
#: the ground truth is null by uncertainty, not by absence. Without this list a correct
#: prediction would count as "invented". The ground-truth files are not modified.
EXCLUSIONS: tuple[Exclusion, ...] = (
    Exclusion(
        "IESCO_0004",
        "history[2026-06].bill",
        "the printed bill amount is uncertain at low resolution, so the ground truth is null",
    ),
    Exclusion(
        "LESCO_0005",
        "history[2025-07].bill",
        "the minus sign is uncertain (the row is overprinted on the table header), so the "
        "ground truth is null",
    ),
    Exclusion(
        "LESCO_0006",
        "level1.arrears",
        "the printed value is ambiguous, so the ground truth is null",
    ),
)


# ------------------------------------------------------------------ pure scoring


def outcome_of(truth: Value, predicted: Value) -> Outcome:
    """The §18.4 outcome of one slot. Decimals compare by value, dates and strings exactly."""
    if truth is None:
        return "correct_null" if predicted is None else "invented"
    if predicted is None:
        return "missed"
    return "correct" if truth == predicted else "wrong"


def _slot(bill_id: str, path: str, group: str, level: Level, outcome: Outcome) -> Slot:
    return Slot(bill_id, path, group, level, outcome)


def _scalar(bill_id: str, path: str, group: str, level: Level, truth: Value, pred: Value) -> Slot:
    return _slot(bill_id, path, group, level, outcome_of(truth, pred))


def line_outcomes(
    truth: Sequence[tuple[str, Decimal]], predicted: Sequence[tuple[str, Decimal]]
) -> list[tuple[str, Outcome]]:
    """Charge or tax lines as a multiset of (type, amount), per §18.4.

    Returns (type, outcome) pairs. An unmatched truth line pairs with an unmatched predicted
    line of the same type as wrong, else it is missed; leftover predicted lines are invented;
    two empty lists are one correct null (type ``""``).
    """
    if not truth and not predicted:
        return [("", "correct_null")]
    remaining = Counter(predicted)
    out: list[tuple[str, Outcome]] = []
    unmatched: list[tuple[str, Decimal]] = []
    for line in truth:
        if remaining[line] > 0:
            remaining[line] -= 1
            out.append((line[0], "correct"))
        else:
            unmatched.append(line)
    for kind, _ in unmatched:
        same = next((p for p in remaining.elements() if p[0] == kind), None)
        if same is None:
            out.append((kind, "missed"))
        else:
            remaining[same] -= 1
            out.append((kind, "wrong"))
    out.extend((kind, "invented") for kind, _ in remaining.elements())
    return out


def _line_slots(
    bill_id: str,
    label: str,
    group: str,
    truth: Sequence[tuple[str, Decimal]],
    predicted: Sequence[tuple[str, Decimal]],
) -> list[Slot]:
    return [
        _slot(bill_id, f"level1.{label}[{kind}]" if kind else f"level1.{label}", group, "level1", o)
        for kind, o in line_outcomes(truth, predicted)
    ]


_LEVEL1_GROUPS = {
    "provider": "identity and dates",
    "tariff": "identity and dates",
    "sanctioned_load_kw": "identity and dates",
    "bill_month": "identity and dates",
    "reading_date": "identity and dates",
    "issue_date": "identity and dates",
    "due_date": "identity and dates",
    "previous_reading": "readings",
    "current_reading": "readings",
    "units_consumed": "readings",
    "total_charges": "charges",
    "total_taxes": "taxes",
    "current_bill": "totals and payables",
    "arrears": "totals and payables",
    "payable_within_due_date": "totals and payables",
    "payable_after_due_date": "totals and payables",
}


def _level1_slots(bill_id: str, truth: ExtractedBill, pred: ExtractedBill) -> list[Slot]:
    # The raw extracted provider is passed on both sides: no provider override (§13.2).
    t = project(truth, truth.provider).to_dict()
    p = project(pred, pred.provider).to_dict()
    slots = [
        _scalar(bill_id, f"level1.{key}", group, "level1", t[key], p[key])
        for key, group in _LEVEL1_GROUPS.items()
    ]
    for label, group in (("charges", "charges"), ("taxes", "taxes")):
        slots += _line_slots(
            bill_id,
            label,
            group,
            [(x["type"], x["amount"]) for x in t[label]],
            [(x["type"], x["amount"]) for x in p[label]],
        )
    return slots


def _fields(model: Any | None, names: Sequence[str]) -> dict[str, Value]:
    return {n: (getattr(model, n) if model is not None else None) for n in names}


def _keyed_slots(
    bill_id: str,
    prefix: str,
    group: str,
    names: Sequence[str],
    truth: Mapping[str, Any],
    pred: Mapping[str, Any],
) -> list[Slot]:
    """Slots for rows matched by key. A row absent from the prediction counts as all null, and
    a predicted row absent from the truth gives one invented slot per non-null field."""
    slots: list[Slot] = []
    for key in sorted(set(truth) | set(pred)):
        t = _fields(truth.get(key), names)
        p = _fields(pred.get(key), names)
        for name in names:
            if key not in truth and p[name] is None:
                continue
            slots.append(
                _scalar(bill_id, f"{prefix}[{key}].{name}", group, "extension", t[name], p[name])
            )
    return slots


def _history_map(bill: ExtractedBill) -> dict[str, Any]:
    rows: dict[str, Any] = {}
    for key, row in _history_keys(bill, []):
        rows.setdefault(key, row)
    return rows


def _payment_key(label: str) -> str:
    try:
        month, year = parse_month_label(label)
    except ValueError:
        return label
    return f"{year:04d}-{month:02d}" if year is not None else label


def _extension_slots(bill_id: str, truth: ExtractedBill, pred: ExtractedBill) -> list[Slot]:
    ext: Level = "extension"
    slots = [
        _scalar(
            bill_id,
            "customer_type",
            "identity and dates",
            ext,
            truth.customer_type,
            pred.customer_type,
        )
    ]

    # Registers: matched by position; labels are free text and are not scored.
    reg_fields = ("previous", "current", "units", "multiplier")
    for i in range(max(len(truth.registers), len(pred.registers))):
        t = _fields(truth.registers[i] if i < len(truth.registers) else None, reg_fields)
        p = _fields(pred.registers[i] if i < len(pred.registers) else None, reg_fields)
        for name in reg_fields:
            if i >= len(truth.registers) and p[name] is None:
                continue
            slots.append(
                _scalar(bill_id, f"registers[{i}].{name}", "readings", ext, t[name], p[name])
            )

    # History per month key. KE bars have no payment column: payment slots are not scored.
    history = ("units", "bill", "status") if truth.provider == "KE" else (
        "units", "bill", "payment_cell", "payment", "status"
    )  # fmt: skip
    slots += _keyed_slots(
        bill_id, "history", "history", history, _history_map(truth), _history_map(pred)
    )
    payments = ("billed", "paid_on", "payment")
    slots += _keyed_slots(
        bill_id, "payment_history", "history", payments,
        {_payment_key(r.label): r for r in reversed(truth.payment_history)},
        {_payment_key(r.label): r for r in reversed(pred.payment_history)},
    )  # fmt: skip

    fuel = ("reference_month", "reference_units", "rate", "source")
    t, p = _fields(truth.fuel_adjustment, fuel), _fields(pred.fuel_adjustment, fuel)
    slots += [
        _scalar(bill_id, f"fuel_adjustment.{n}", "fuel adjustment", ext, t[n], p[n]) for n in fuel
    ]

    tier_fields = ("date_from", "date_to", "surcharge", "percent", "payable")
    slots += _keyed_slots(
        bill_id, "late_tiers", "late tiers", tier_fields,
        {t.window: t for t in reversed(truth.late_tiers)},
        {t.window: t for t in reversed(pred.late_tiers)},
    )  # fmt: skip

    for name in type(truth.printed_totals).model_fields:
        slots.append(
            _scalar(
                bill_id, f"printed_totals.{name}", "totals and payables", ext,
                getattr(truth.printed_totals, name), getattr(pred.printed_totals, name),
            )
        )  # fmt: skip

    # Net-metering evidence, as a set.
    have, got = set(truth.net_metering_evidence), set(pred.net_metering_evidence)
    if not have and not got:
        slots.append(
            _slot(bill_id, "net_metering_evidence", "identity and dates", ext, "correct_null")
        )
    slots += [
        _slot(bill_id, f"net_metering_evidence[{code}]", "identity and dates", ext,
              "correct" if code in got else "missed")
        for code in sorted(have)
    ]  # fmt: skip
    slots += [
        _slot(bill_id, f"net_metering_evidence[{code}]", "identity and dates", ext, "invented")
        for code in sorted(got - have)
    ]
    return slots


def score_bill(bill_id: str, truth: ExtractedBill, pred: ExtractedBill) -> list[Slot]:
    """Every scored slot of one bill: Level 1 first, then the extension fields."""
    return _level1_slots(bill_id, truth, pred) + _extension_slots(bill_id, truth, pred)


def apply_exclusions(
    slots: Sequence[Slot], exclusions: Sequence[Exclusion], bill_ids: Sequence[str]
) -> tuple[list[Slot], list[Exclusion]]:
    """Drop the excluded slots. An exclusion for an evaluated bill that matches no slot raises,
    so a renamed slot cannot silently turn an exclusion into a no-op."""
    applicable = [e for e in exclusions if e.bill_id in bill_ids]
    dropped = {(e.bill_id, e.path) for e in applicable}
    present = {(s.bill_id, s.path) for s in slots}
    stale = sorted(dropped - present)
    if stale:
        raise EvaluationError(f"exclusion matches no scored slot: {stale[0][0]} {stale[0][1]}")
    return [s for s in slots if (s.bill_id, s.path) not in dropped], applicable


def tally(slots: Sequence[Slot]) -> dict[str, Any]:
    """The five counts, the total, §18.4 accuracy and value-only recall."""
    counts = Counter(s.outcome for s in slots)
    five: dict[str, int] = {o: counts[o] for o in OUTCOMES}
    total = sum(five.values())
    good = five["correct"] + five["correct_null"]
    valued = five["correct"] + five["missed"] + five["wrong"]
    return {
        **five,
        "slots": total,
        "accuracy": round(good / total, 4) if total else None,
        "value_recall": round(five["correct"] / valued, 4) if valued else None,
    }


def _group_by(slots: Sequence[Slot], key: Any) -> dict[str, Any]:
    names = sorted({key(s) for s in slots})
    return {n: tally([s for s in slots if key(s) == n]) for n in names}


def summarize(slots: Sequence[Slot]) -> dict[str, Any]:
    """All breakdowns of a set of slots; deterministic order, no values."""
    by_group = {g: tally([s for s in slots if s.group == g]) for g in GROUPS}
    return {
        "overall": tally(slots),
        "level1": tally([s for s in slots if s.level == "level1"]),
        "extension": tally([s for s in slots if s.level == "extension"]),
        "by_utility": _group_by(slots, lambda s: expected_provider(s.bill_id) or "other"),
        "by_group": {g: t for g, t in by_group.items() if t["slots"]},
        "by_bill": _group_by(slots, lambda s: s.bill_id),
        "by_path": _group_by(slots, lambda s: s.path),
    }


# ------------------------------------------------------------------ report


def _problem_paths(slots: Sequence[Slot]) -> list[dict[str, str]]:
    return [
        {"bill_id": s.bill_id, "path": s.path, "outcome": s.outcome}
        for s in slots
        if s.outcome not in ("correct", "correct_null")
    ]


def scoring_section(slots: Sequence[Slot], excluded: Sequence[Exclusion]) -> dict[str, Any]:
    """The reproducible part of a report: the same inputs always give the same section."""
    return {
        "summary": summarize(slots),
        "slots": [
            {
                "bill_id": s.bill_id,
                "path": s.path,
                "group": s.group,
                "level": s.level,
                "outcome": s.outcome,
            }
            for s in slots
        ],
        "not_correct": _problem_paths(slots),
        "exclusions": [
            {"bill_id": e.bill_id, "path": e.path, "reason": e.reason} for e in excluded
        ],
    }


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%"


def _count_row(name: str, t: Mapping[str, Any]) -> str:
    return (
        f"| {name} | {t['correct']} | {t['correct_null']} | {t['missed']} | {t['wrong']} | "
        f"{t['invented']} | {t['slots']} | {_pct(t['accuracy'])} | {_pct(t['value_recall'])} |"
    )


_TABLE_HEAD = (
    "| | correct | correct null | missed | wrong | invented | slots | accuracy | value recall |\n"
    "|---|---:|---:|---:|---:|---:|---:|---:|---:|"
)


def render_markdown(report: Mapping[str, Any]) -> str:
    """The human-readable report. Deterministic for a given report; no bill values."""
    scoring, summary = report["scoring"], report["scoring"]["summary"]
    lines = [
        f"# Evaluation report {report['run_id']}",
        "",
        f"Baseline by **{report['mode']}** on the {report['bills_evaluated']} training bills. "
        f"Model `{report['model']}`, git `{report['git_commit'] or 'unknown'}`"
        f"{' (dirty)' if report['git_dirty'] else ''}, finished {report['finished']}. "
        f"Gemini requests made: {report['requests_made']}. "
        f"Scoring hash `{report['scoring_sha256']}`.",
        "",
        "Accuracy = (correct + correct null) / (ground-truth slots + invented extras), the sum of "
        "the five counts (SPEC §18.4, assumption O2: per-field exact match, unconfirmed by the "
        "organizers). Value recall = correct / (correct + missed + wrong).",
        "",
        "## Aggregate",
        "",
        _TABLE_HEAD,
        _count_row("Level 1", summary["level1"]),
        _count_row("Extension fields", summary["extension"]),
        _count_row("All", summary["overall"]),
        "",
        "## By utility",
        "",
        _TABLE_HEAD,
        *(_count_row(n, t) for n, t in summary["by_utility"].items()),
        "",
        "## By field group",
        "",
        _TABLE_HEAD,
        *(_count_row(n, t) for n, t in summary["by_group"].items()),
        "",
        "## By bill",
        "",
        _TABLE_HEAD,
        *(_count_row(n, t) for n, t in summary["by_bill"].items()),
        "",
        "## Slots that are not correct",
        "",
    ]
    bad = scoring["not_correct"]
    if bad:
        lines += ["| bill | field path | outcome |", "|---|---|---|"]
        lines += [f"| {b['bill_id']} | `{b['path']}` | {b['outcome']} |" for b in bad]
    else:
        lines.append("None.")
    lines += ["", "## Excluded ground-truth slots", ""]
    lines += [f"- {e['bill_id']} `{e['path']}`: {e['reason']}." for e in scoring["exclusions"]]
    lines += [
        "",
        "## Provenance",
        "",
        "| bill | cache hit | replay record | original record | bill request |",
        "|---|---|---|---|---|",
        *(
            f"| {b['bill_id']} | {b['cache_hit']} | `{b['interaction_record_id']}` | "
            f"`{b['original_record_id']}` | `{b['bill_request_id']}` |"
            for b in report["bills"]
        ),
        "",
        "Prompts: "
        + ", ".join(
            f"`{p['name']}` {p['version']} (`{p['sha256'][:12]}`)" for p in report["prompts"]
        )
        + f". Response schema `{report['response_schema_sha256'][:12]}`.",
        "",
        "Full per-slot outcomes are in the JSON report of the same run ID.",
        "",
    ]
    return "\n".join(lines)


def build_report(
    run_id: str,
    settings: Settings,
    scoring: Mapping[str, Any],
    bills: Sequence[Mapping[str, Any]],
    ground_truth_sha256: Mapping[str, str],
    requests_made: int,
) -> dict[str, Any]:
    """Run metadata around the reproducible ``scoring`` section. No bill values."""
    prompts = [load_prompt(PROMPTS_DIR / f"{name}.md") for name in ("extraction", "schema_repair")]
    commit, dirty = _git_state()
    return {
        "run_id": run_id,
        "finished": utc_now(),
        "mode": "cache replay",
        "model": settings.model_name,
        "prompts": [{"name": p.name, "version": p.version, "sha256": p.sha256} for p in prompts],
        "response_schema_sha256": sha256_hex(canonical_json(gemini_response_schema())),
        "git_commit": commit,
        "git_dirty": dirty,
        "requests_made": requests_made,
        "bills_evaluated": len(bills),
        "ground_truth_sha256": dict(sorted(ground_truth_sha256.items())),
        "bills": list(bills),
        "scoring_sha256": sha256_hex(canonical_json(scoring)),
        "scoring": dict(scoring),
    }


def write_reports(report: Mapping[str, Any], out_dir: Path) -> tuple[Path, Path]:
    """Write ``<run_id>.json`` and ``<run_id>.md``. An existing report is never overwritten."""
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path, md_path = out_dir / f"{report['run_id']}.json", out_dir / f"{report['run_id']}.md"
    with json_path.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(report, indent=2) + "\n")
    with md_path.open("x", encoding="utf-8") as handle:
        handle.write(render_markdown(report))
    return json_path, md_path


# ------------------------------------------------------------------ cache replay


class _NoSdk:
    """Stands in for the Gemini SDK: replay never reaches it."""

    @property
    def models(self) -> Any:
        raise EvaluationError("cache replay must not use the Gemini SDK")


class ReplayOnlyClient(GeminiClient):
    """A client that computes cache keys but refuses to send: a cache miss cannot reach Gemini."""

    def __init__(self, settings: Settings, log: InteractionLog) -> None:
        super().__init__(settings, log, sdk=_NoSdk())
        self.blocked = 0

    def generate(
        self,
        image: Any,
        prompt: Any,
        schema: dict[str, Any],
        *,
        kind: Any,
        bill_request_id: str | None = None,
        run_id: str = "",
        parent_record_id: str | None = None,
        attempt: int = 1,
        original_sha256: str = "",
    ) -> GenerationResult:
        self.blocked += 1
        raise ModelError("cache replay only: no cache entry, and no request is made")


def load_ground_truth(directory: Path) -> tuple[dict[str, ExtractedBill], dict[str, str]]:
    """Validate all five files first, then load them. Raises ``EvaluationError``."""
    problems = validate_directory(directory)
    if problems:
        raise EvaluationError(
            f"the ground truth is not valid ({len(problems)} problem(s)); first: {problems[0]}"
        )
    loaded: dict[str, ExtractedBill] = {}
    hashes: dict[str, str] = {}
    for bill_id in TRAIN_BILL_IDS:
        raw = (directory / f"{bill_id}.json").read_bytes()
        try:
            loaded[bill_id] = ExtractedBill.model_validate_json(raw)
        except ValidationError:  # pragma: no cover - validate_directory already checked it
            raise EvaluationError(f"{bill_id}: the ground truth does not load") from None
        hashes[bill_id] = sha256_hex(raw)
    return loaded, hashes


def replay_extractor(
    settings: Settings, log: InteractionLog, cache_dir: Path = CACHE_DIR
) -> tuple[Extractor, ReplayOnlyClient]:
    """The real extractor with the frozen prompts, over a client that cannot send."""
    client = ReplayOnlyClient(settings, log)
    extraction_path, repair_path = PROMPTS_DIR / "extraction.md", PROMPTS_DIR / "schema_repair.md"
    extractor = Extractor(
        client,
        log,
        _require_written(load_prompt(extraction_path), extraction_path),
        _require_written(load_prompt(repair_path), repair_path),
        cache_dir=cache_dir,
    )
    return extractor, client


def _find_image(folder: Path, bill_id: str) -> Path:
    found = sorted(p for p in folder.glob(f"{bill_id}.*") if p.is_file())
    if not found:
        raise EvaluationError(f"{bill_id}: no image in {folder.name}")
    return found[0]


def replay_predictions(
    bills_dir: Path,
    settings: Settings,
    run_id: str,
    *,
    redaction_path: Path = REDACTION_CONFIG_PATH,
    log: InteractionLog | None = None,
    cache_dir: Path = CACHE_DIR,
) -> tuple[dict[str, ExtractedBill], list[dict[str, Any]], int]:
    """The cached prediction of every training bill, with provenance and the request count.

    Each bill passes the redaction gate. A bill that is not a valid cache hit stops the run.
    """
    if settings.model_name != PINNED_MODEL:
        raise EvaluationError(
            f"MODEL_NAME is {settings.model_name}; the baseline is pinned to {PINNED_MODEL}"
        )
    log = log or InteractionLog(secrets=[settings.gemini_api_key])
    ex, client = replay_extractor(settings, log, cache_dir)
    config = redaction.load_config(redaction_path)
    predictions: dict[str, ExtractedBill] = {}
    provenance: list[dict[str, Any]] = []
    for bill_id in TRAIN_BILL_IDS:
        try:
            image, original_sha256 = imaging.load_image(_find_image(bills_dir, bill_id))
            redacted = redaction.redact(image, original_sha256, bill_id, config)
            result = ex.extract(
                redacted, original_sha256, bill_request_id=str(uuid.uuid4()), run_id=run_id
            )
        except (ImageError, RedactionError, ModelError, ExtractionError, ConfigError) as exc:
            raise EvaluationError(f"{bill_id}: cache replay failed: {exc}") from None
        if not result.cache_hit or not result.source_record_id:
            raise EvaluationError(f"{bill_id}: the prediction did not come from the cache")
        predictions[bill_id] = result.bill
        provenance.append(
            {
                "bill_id": bill_id,
                "cache_hit": True,
                "interaction_record_id": result.record_id,
                "original_record_id": result.source_record_id,
                "bill_request_id": result.bill_request_id,
            }
        )
    return predictions, provenance, client.blocked


def evaluate_replay(
    gt_dir: Path,
    bills_dir: Path,
    out_dir: Path,
    *,
    settings: Settings | None = None,
    redaction_path: Path = REDACTION_CONFIG_PATH,
    log: InteractionLog | None = None,
    cache_dir: Path = CACHE_DIR,
    exclusions: Sequence[Exclusion] = EXCLUSIONS,
    run_id: str | None = None,
) -> tuple[dict[str, Any], tuple[Path, Path]]:
    """Validate the ground truth, replay the cached predictions, score and write both reports."""
    truth, gt_hashes = load_ground_truth(gt_dir)
    settings = replace(settings or load_settings(), stage="evaluate")
    run = run_id or str(uuid.uuid4())
    predictions, provenance, requests = replay_predictions(
        bills_dir, settings, run, redaction_path=redaction_path, log=log, cache_dir=cache_dir
    )
    if requests:
        raise EvaluationError("a request was attempted during cache replay")
    slots = [s for b in TRAIN_BILL_IDS for s in score_bill(b, truth[b], predictions[b])]
    kept, excluded = apply_exclusions(slots, exclusions, list(TRAIN_BILL_IDS))
    report = build_report(
        run, settings, scoring_section(kept, excluded), provenance, gt_hashes, requests
    )
    return report, write_reports(report, out_dir)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="evaluate.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("--gt", type=Path, default=DEFAULT_GT, help="ground-truth folder")
    parser.add_argument("--bills", type=Path, default=DEFAULT_BILLS, help="training images")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="report folder")
    parser.add_argument("--model", default=PINNED_MODEL, help=f"only {PINNED_MODEL} (pinned)")
    parser.add_argument("--runs", type=int, default=1, help="only 1 (multi-run is deferred)")
    args = parser.parse_args(argv)
    if args.model != PINNED_MODEL or args.runs != 1:
        print(
            f"ERROR the baseline is a single cache replay of {PINNED_MODEL}; other models and "
            "multi-run evaluation are deferred",
            file=sys.stderr,
        )
        return 1
    try:
        report, (json_path, md_path) = evaluate_replay(args.gt, args.bills, args.out)
    except PearlSenseError as exc:
        print(f"STOPPED, no report was written: {exc}", file=sys.stderr)
        return 1
    summary = report["scoring"]["summary"]
    for name in ("level1", "extension", "overall"):
        t = summary[name]
        print(
            f"{name}: {t['correct']} correct, {t['correct_null']} correct null, {t['missed']} "
            f"missed, {t['wrong']} wrong, {t['invented']} invented of {t['slots']}; accuracy "
            f"{_pct(t['accuracy'])}, value recall {_pct(t['value_recall'])}"
        )
    print(f"model {report['model']}")
    print(f"run {report['run_id']}: report {json_path.relative_to(REPO_ROOT)}")
    print(f"markdown {md_path.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
