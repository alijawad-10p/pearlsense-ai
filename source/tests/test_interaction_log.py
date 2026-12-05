"""Interaction-log writer tests (SPEC §16.3, §18.2). No network, no real client."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from interaction_log import InteractionLog, InteractionRecord

REQUIRED_FIELDS = {
    "record_id",
    "parent_record_id",
    "run_id",
    "bill_request_id",
    "bill_id",
    "kind",
    "attempt",
    "stage",
    "timestamp_start",
    "timestamp_end",
    "latency_ms",
    "model_requested",
    "model_version_reported",
    "sdk_version",
    "prompt_name",
    "prompt_version",
    "prompt_sha256",
    "rendered_prompt",
    "response_schema_sha256",
    "generation_settings",
    "original_sha256",
    "masked_sha256",
    "redaction_entry_sha256",
    "mask_count",
    "cache_key",
    "cache",
    "outcome",
    "error_class",
    "http_status",
    "error_message",
    "quota_details",
    "finish_reason",
    "usage",
    "raw_response_text",
    "validation_errors",
    "git_commit",
    "git_dirty",
    "app_version",
}


ERRORS = [{"path": "bill_month", "type": "missing"}]


def _lines(path: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_record_has_every_spec_field(tmp_path: Path) -> None:
    log = InteractionLog(tmp_path / "log.jsonl")
    log.write(InteractionRecord(kind="extraction", bill_request_id="b1"))
    (record,) = _lines(tmp_path / "log.jsonl")
    assert set(record) == REQUIRED_FIELDS
    assert record["timestamp_end"] != ""


def test_a_429_then_success_writes_two_linked_records(tmp_path: Path) -> None:
    log = InteractionLog(tmp_path / "log.jsonl")
    first = InteractionRecord(
        kind="extraction", bill_request_id="b1", outcome="transient_error", http_status=429
    )
    log.write(first)
    second = InteractionRecord(
        kind="extraction", bill_request_id="b1", attempt=2, parent_record_id=first.record_id
    )
    with log.attempt(second):
        pass
    one, two = _lines(tmp_path / "log.jsonl")
    assert (one["outcome"], two["outcome"]) == ("transient_error", "ok")
    assert two["parent_record_id"] == one["record_id"]
    assert one["bill_request_id"] == two["bill_request_id"]


def test_invalid_then_repaired_records_are_linked(tmp_path: Path) -> None:
    log = InteractionLog(tmp_path / "log.jsonl")
    extraction = InteractionRecord(
        kind="extraction",
        bill_request_id="b1",
        outcome="validation_failed",
        validation_errors=ERRORS,
    )
    log.write(extraction)
    log.write(
        InteractionRecord(
            kind="schema_repair", bill_request_id="b1", parent_record_id=extraction.record_id
        )
    )
    first, repair = _lines(tmp_path / "log.jsonl")
    assert first["outcome"] == "validation_failed"
    assert repair["kind"] == "schema_repair"
    assert repair["parent_record_id"] == first["record_id"]


def test_an_exception_still_writes_its_record_and_is_reraised(tmp_path: Path) -> None:
    log = InteractionLog(tmp_path / "log.jsonl")
    record = InteractionRecord(kind="extraction", bill_request_id="b1")
    with pytest.raises(RuntimeError, match="boom"), log.attempt(record):
        raise RuntimeError("boom")
    (written,) = _lines(tmp_path / "log.jsonl")
    assert written["outcome"] == "model_error"
    assert written["error_class"] == "RuntimeError"
    assert written["error_message"] == "boom"


def _fail_as_blocked(record: InteractionRecord) -> None:
    record.outcome = "blocked"
    raise ValueError("blocked")


def test_a_preset_outcome_is_kept_when_the_body_raises(tmp_path: Path) -> None:
    log = InteractionLog(tmp_path / "log.jsonl")
    record = InteractionRecord(kind="extraction", bill_request_id="b1")
    with pytest.raises(ValueError, match="blocked"), log.attempt(record):
        _fail_as_blocked(record)
    (written,) = _lines(tmp_path / "log.jsonl")
    assert written["outcome"] == "blocked"


def test_no_api_key_appears_in_any_record(tmp_path: Path) -> None:
    secret = "my-secret-key-value"
    log = InteractionLog(tmp_path / "log.jsonl", secrets=[secret])
    shaped = "AIza" + "A" * 35
    log.write(
        InteractionRecord(
            kind="extraction",
            bill_request_id="b1",
            error_message=f"auth failed for {secret}",
            rendered_prompt=f"x {shaped} y",
            generation_settings={"note": [secret]},
        )
    )
    text = (tmp_path / "log.jsonl").read_text(encoding="utf-8")
    assert secret not in text
    assert shaped not in text
    assert "[REDACTED:secret]" in text


def test_error_message_is_truncated(tmp_path: Path) -> None:
    log = InteractionLog(tmp_path / "log.jsonl")
    log.write(InteractionRecord(kind="poc", bill_request_id="b1", error_message="x" * 5000))
    (record,) = _lines(tmp_path / "log.jsonl")
    assert len(str(record["error_message"])) == 500


def test_records_append_one_json_line_each(tmp_path: Path) -> None:
    log = InteractionLog(tmp_path / "nested" / "log.jsonl")
    for _ in range(3):
        log.write(InteractionRecord(kind="cache_hit", bill_request_id="b1", cache="hit"))
    assert len(_lines(tmp_path / "nested" / "log.jsonl")) == 3
