"""Extractor tests (SPEC §9.5 to §9.7, §13.1): cache, retries, repair. Fake SDK; no network."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from factories import make_bill
from PIL import Image
from support import (
    ScriptedModels,
    approved_image,
    client_error,
    make_extractor,
    quota_error,
    reply,
    server_error,
)

import extractor as extractor_module
from cache import read_entry
from config import ConfigError, ExtractionError, ModelError, Settings
from extractor import (
    BACKOFF_SECONDS,
    PROMPTS_DIR,
    build_extractor,
    render_repair_prompt,
)
from gemini_client import TransientModelError, load_prompt

VALID = make_bill(provider="IESCO").model_dump_json()
INVALID = json.dumps({"provider": "SECRET-PROVIDER"})


def records(path: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_a_valid_response_is_returned_logged_and_cached(tmp_path: Path) -> None:
    models = ScriptedModels(reply(VALID))
    ex, log = make_extractor(tmp_path, models)
    image, digest = approved_image()
    result = ex.extract(image, digest)
    assert result.bill.provider == "IESCO" and not result.cache_hit and not result.repaired
    assert len(models.calls) == 1
    assert [r["outcome"] for r in records(log)] == ["ok"]
    key = ex._client.request_key(image, ex._extraction, ex._schema, digest)
    cached = read_entry(key, tmp_path / "cache")
    assert cached is not None and cached.record_id == result.record_id


def test_a_cache_hit_makes_no_request_and_is_logged(tmp_path: Path) -> None:
    models = ScriptedModels(reply(VALID))
    ex, log = make_extractor(tmp_path, models)
    image, digest = approved_image()
    first = ex.extract(image, digest)
    second = ex.extract(image, digest)
    assert second.cache_hit and second.bill == first.bill and len(models.calls) == 1
    hit = records(log)[-1]
    assert hit["kind"] == "cache_hit" and hit["cache"] == "hit"
    assert hit["parent_record_id"] == first.record_id and hit["raw_response_text"] is None
    assert second.source_record_id == first.record_id and first.source_record_id == ""


def test_no_cache_forces_a_fresh_request(tmp_path: Path) -> None:
    models = ScriptedModels(reply(VALID), reply(VALID))
    ex, _ = make_extractor(tmp_path, models)
    image, digest = approved_image()
    ex.extract(image, digest)
    assert not ex.extract(image, digest, use_cache=False).cache_hit
    assert len(models.calls) == 2


def test_an_invalid_cache_entry_is_a_miss(tmp_path: Path) -> None:
    models = ScriptedModels(reply(INVALID), reply(VALID), reply(VALID))
    ex, _ = make_extractor(tmp_path, models)
    image, digest = approved_image()
    ex.extract(image, digest)
    key = ex._client.request_key(image, ex._extraction, ex._schema, digest)
    (tmp_path / "cache" / f"{key}.json").write_text("{not json", encoding="utf-8")
    assert not ex.extract(image, digest).cache_hit


def test_transient_errors_are_retried_twice_with_backoff(tmp_path: Path) -> None:
    models = ScriptedModels(server_error(), server_error(), reply(VALID))
    sleeps: list[float] = []
    ex, log = make_extractor(tmp_path, models, sleeps)
    image, digest = approved_image()
    ex.extract(image, digest)
    assert len(models.calls) == 3 and sleeps == list(BACKOFF_SECONDS)
    rows = records(log)
    assert [r["attempt"] for r in rows] == [1, 2, 3]
    assert [r["outcome"] for r in rows] == ["transient_error", "transient_error", "ok"]
    assert rows[1]["parent_record_id"] == rows[0]["record_id"]
    assert rows[2]["parent_record_id"] == rows[1]["record_id"]


def test_three_transient_failures_raise_a_model_error(tmp_path: Path) -> None:
    models = ScriptedModels(server_error(), server_error(), server_error())
    ex, _ = make_extractor(tmp_path, models)
    image, digest = approved_image()
    with pytest.raises(ModelError, match="gave up after 3 attempts"):
        ex.extract(image, digest)
    assert len(models.calls) == 3


def test_a_non_transient_error_is_not_retried(tmp_path: Path) -> None:
    models = ScriptedModels(client_error())
    sleeps: list[float] = []
    ex, _ = make_extractor(tmp_path, models, sleeps)
    image, digest = approved_image()
    with pytest.raises(ModelError):
        ex.extract(image, digest)
    assert len(models.calls) == 1 and sleeps == []


def test_an_invalid_response_gets_exactly_one_repair(tmp_path: Path) -> None:
    models = ScriptedModels(reply(INVALID), reply(VALID))
    ex, log = make_extractor(tmp_path, models)
    image, digest = approved_image()
    result = ex.extract(image, digest)
    assert result.repaired and result.bill.provider == "IESCO" and len(models.calls) == 2
    sent = models.prompt_text(1)
    assert sent.startswith("Read the bill.") and "Fix the listed errors." in sent
    errors_part = sent.split("## Validation errors")[1]
    assert "- provider:" in errors_part and "SECRET-PROVIDER" not in errors_part
    rows = records(log)
    assert [r["kind"] for r in rows] == ["extraction", "extraction", "schema_repair"]
    invalid = rows[1]
    assert (
        invalid["outcome"] == "validation_failed"
        and invalid["parent_record_id"] == (rows[0]["record_id"])
    )
    assert all(set(e) == {"path", "type"} for e in invalid["validation_errors"])  # type: ignore[attr-defined]
    assert "SECRET-PROVIDER" not in json.dumps(invalid)
    assert rows[2]["prompt_version"] == "schema_repair-v1"
    assert rows[2]["parent_record_id"] == rows[0]["record_id"]


def test_a_second_invalid_response_raises_and_is_not_cached(tmp_path: Path) -> None:
    models = ScriptedModels(reply(INVALID), reply("not json"))
    ex, log = make_extractor(tmp_path, models)
    image, digest = approved_image()
    with pytest.raises(ExtractionError, match="still invalid after one repair") as info:
        ex.extract(image, digest)
    assert "SECRET" not in str(info.value) and len(models.calls) == 2
    assert not (tmp_path / "cache").exists()
    assert [r["outcome"] for r in records(log)].count("validation_failed") == 2


def test_repair_requests_retry_transient_errors_too(tmp_path: Path) -> None:
    models = ScriptedModels(reply(INVALID), server_error(), reply(VALID))
    ex, _ = make_extractor(tmp_path, models)
    image, digest = approved_image()
    assert ex.extract(image, digest).repaired and len(models.calls) == 3


def test_only_a_redacted_image_can_be_extracted(tmp_path: Path) -> None:
    models = ScriptedModels()
    ex, log = make_extractor(tmp_path, models)
    for bad in (Image.new("RGB", (4, 4)), b"bytes", tmp_path / "x.png"):
        with pytest.raises(TypeError):
            ex.extract(bad, "0" * 64)  # type: ignore[arg-type]
    assert models.calls == [] and not log.exists()


def test_repair_prompt_lists_paths_and_types_only() -> None:
    extraction = load_prompt(PROMPTS_DIR / "extraction.md")
    repair = load_prompt(PROMPTS_DIR / "schema_repair.md")
    built = render_repair_prompt(extraction, repair, "PREV", [{"path": "a.b", "type": "missing"}])
    assert built.name == "schema_repair" and built.sha256 == repair.sha256
    assert built.text.endswith("- a.b: missing") and "PREV" in built.text


def test_build_extractor_uses_the_written_prompts_and_refuses_placeholders(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = Settings("google", "m", "AIza" + "k" * 35, 3072, "")
    from interaction_log import InteractionLog

    ex = build_extractor(settings, InteractionLog(tmp_path / "l.jsonl"))
    assert ex._extraction.version == "extraction-v1" and ex._repair.version == "schema_repair-v1"
    placeholder = tmp_path / "prompts"
    placeholder.mkdir()
    for name in ("extraction", "schema_repair"):
        (placeholder / f"{name}.md").write_text(
            f"---\nname: {name}\nversion: {name}-v0\nstage: 0\n---\n\nx\n", encoding="utf-8"
        )
    monkeypatch.setattr(extractor_module, "PROMPTS_DIR", placeholder)
    with pytest.raises(ConfigError, match="placeholder"):
        build_extractor(settings, InteractionLog(tmp_path / "l.jsonl"))


def test_a_header_delay_is_honoured_instead_of_the_backoff(tmp_path: Path) -> None:
    models = ScriptedModels(server_error(header="7"), server_error(header="0.5"), reply(VALID))
    sleeps: list[float] = []
    ex, _ = make_extractor(tmp_path, models, sleeps)
    image, digest = approved_image()
    ex.extract(image, digest)
    assert sleeps == [7.0, 0.5] and len(models.calls) == 3


def test_a_429_with_a_retry_info_body_delay_is_honoured(tmp_path: Path) -> None:
    models = ScriptedModels(server_error(body_delay="12s", code=429), reply(VALID))
    sleeps: list[float] = []
    ex, _ = make_extractor(tmp_path, models, sleeps)
    image, digest = approved_image()
    ex.extract(image, digest)
    assert sleeps == [12.0]


def test_the_backoff_is_the_fallback_when_no_delay_is_given(tmp_path: Path) -> None:
    models = ScriptedModels(server_error(header="junk"), server_error(), reply(VALID))
    sleeps: list[float] = []
    ex, _ = make_extractor(tmp_path, models, sleeps)
    image, digest = approved_image()
    ex.extract(image, digest)
    assert sleeps == list(BACKOFF_SECONDS)


def test_a_long_provider_delay_is_honoured_without_a_cap(tmp_path: Path) -> None:
    models = ScriptedModels(server_error(header="3600", code=429), reply(VALID))
    sleeps: list[float] = []
    ex, _ = make_extractor(tmp_path, models, sleeps)
    image, digest = approved_image()
    ex.extract(image, digest)
    assert sleeps == [3600.0] and len(models.calls) == 2


def test_attempts_stay_bounded_at_three_whatever_the_delays(tmp_path: Path) -> None:
    models = ScriptedModels(*[server_error(header="120")] * 3, reply(VALID))
    sleeps: list[float] = []
    ex, _ = make_extractor(tmp_path, models, sleeps)
    image, digest = approved_image()
    with pytest.raises(ModelError, match="gave up after 3 attempts"):
        ex.extract(image, digest)
    assert len(models.calls) == 3 and sleeps == [120.0, 120.0]
    assert len(models.script) == 1  # the fourth scripted reply was never requested


def test_an_unusable_delay_falls_back_to_the_backoff_per_attempt(tmp_path: Path) -> None:
    models = ScriptedModels(server_error(header="9"), server_error(header="nan"), reply(VALID))
    sleeps: list[float] = []
    ex, _ = make_extractor(tmp_path, models, sleeps)
    image, digest = approved_image()
    ex.extract(image, digest)
    assert sleeps == [9.0, BACKOFF_SECONDS[1]]


def test_a_daily_quota_response_fails_at_once_even_with_a_retry_delay(tmp_path: Path) -> None:
    quota = quota_error("GenerateRequestsPerDayPerProjectPerModel-FreeTier", header="43200")
    models = ScriptedModels(quota, reply(VALID))
    sleeps: list[float] = []
    ex, log = make_extractor(tmp_path, models, sleeps)
    image, digest = approved_image()
    with pytest.raises(ModelError, match="daily quota exhausted") as info:
        ex.extract(image, digest)
    assert not isinstance(info.value, TransientModelError)
    assert len(models.calls) == 1 and sleeps == []
    (row,) = records(log)
    assert row["outcome"] == "model_error" and row["http_status"] == 429


def test_a_per_minute_quota_429_is_still_retried_with_its_delay(tmp_path: Path) -> None:
    quota = quota_error("GenerateRequestsPerMinutePerProjectPerModel-FreeTier", header="45")
    models = ScriptedModels(quota, reply(VALID))
    sleeps: list[float] = []
    ex, _ = make_extractor(tmp_path, models, sleeps)
    image, digest = approved_image()
    ex.extract(image, digest)
    assert sleeps == [45.0] and len(models.calls) == 2
