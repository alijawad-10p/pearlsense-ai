"""Gemini client wrapper tests (SPEC §9.1, §16.3, §18.2). A fake SDK; no network, no real image."""

from __future__ import annotations

import io
import json
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from google.genai import errors as genai_errors
from PIL import Image

import gemini_client
import imaging
import redaction
from cache import sha256_hex
from config import ModelError, Settings
from gemini_client import GeminiClient, Prompt, TransientModelError, load_prompt
from interaction_log import InteractionLog
from redaction import RedactionConfig
from schemas import gemini_response_schema

KEY = "AIza" + "x" * 35  # a fake key shaped like a real one
SHA = "f" * 64


def settings(max_side: int = 3072) -> Settings:
    return Settings("google", "model-x", KEY, max_side, "")


def redacted(size: tuple[int, int] = (60, 40)) -> redaction.RedactedImage:
    img = Image.new("RGB", size, (190, 150, 90))
    entry = redaction.Entry(
        original_sha256=SHA, width=size[0], height=size[1], reviewed=False,
        regions=[redaction.Region(box=(2, 2, 20, 12), reason="person_name")],
    )  # fmt: skip
    shown = redaction.preview(img, SHA, "bill1", entry)
    done = redaction.approve(entry, shown)
    return redaction.redact(img, SHA, "bill1", RedactionConfig.model_validate({"bill1": done}))


PROMPT = Prompt("poc", "poc-v0", "1" * 64, "Read this bill.")


def response(
    text: str | None = '{"ok":true}', finish: str = "STOP", block: str | None = None
) -> SimpleNamespace:
    return SimpleNamespace(
        text=text,
        model_version="model-x-001",
        candidates=[SimpleNamespace(finish_reason=SimpleNamespace(name=finish))],
        prompt_feedback=SimpleNamespace(block_reason=block) if block else None,
        usage_metadata=SimpleNamespace(
            prompt_token_count=11, candidates_token_count=5, total_token_count=16
        ),
    )


class FakeModels:
    def __init__(self, result: Any = None, error: BaseException | None = None) -> None:
        self.result, self.error = result, error
        self.calls: list[dict[str, Any]] = []

    def generate_content(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if self.error is not None:
            raise self.error
        return self.result

    def list(self) -> list[Any]:
        if self.error is not None:
            raise self.error
        return [
            SimpleNamespace(
                name="models/b-flash", display_name="B", input_token_limit=10,
                output_token_limit=5, supported_actions=["generateContent"],
            ),
            SimpleNamespace(
                name="models/a-embed", display_name="A", input_token_limit=1,
                output_token_limit=1, supported_actions=["embedContent"],
            ),
            SimpleNamespace(
                name="models/a-pro", display_name="P", input_token_limit=20,
                output_token_limit=9, supported_actions=["generateContent"],
            ),
        ]  # fmt: skip


class FakeSdk:
    def __init__(self, models: FakeModels) -> None:
        self.models = models


def make(tmp_path: Path, models: FakeModels, max_side: int = 3072) -> tuple[GeminiClient, Path]:
    path = tmp_path / "llm.jsonl"
    client = GeminiClient(settings(max_side), InteractionLog(path, secrets=[KEY]), FakeSdk(models))
    return client, path


def records(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


# ------------------------------------------------------------------------ the guard


@pytest.mark.parametrize(
    "bad", [Image.new("RGB", (4, 4)), b"\x89PNG", "bill.png", None, Path("a.png")]
)
def test_only_a_redacted_image_is_accepted(tmp_path: Path, bad: Any) -> None:
    models = FakeModels(response())
    client, path = make(tmp_path, models)
    with pytest.raises(TypeError):
        client.generate(bad, PROMPT, {}, kind="poc")
    assert models.calls == [] and not path.exists()


def test_a_preview_cannot_be_sent(tmp_path: Path) -> None:
    img = Image.new("RGB", (40, 30), (1, 2, 3))
    entry = redaction.Entry(original_sha256=SHA, width=40, height=30, reviewed=False, regions=[])
    shown = redaction.preview(img, SHA, "bill1", entry)
    models = FakeModels(response())
    client, path = make(tmp_path, models)
    with pytest.raises(TypeError):
        client.generate(shown, PROMPT, {}, kind="poc")  # type: ignore[arg-type]
    assert models.calls == [] and not path.exists()


# ------------------------------------------------------------------- the request


def test_the_request_uses_the_validated_sdk_parameters(tmp_path: Path) -> None:
    models = FakeModels(response())
    client, _ = make(tmp_path, models)
    schema = gemini_response_schema()
    client.generate(redacted(), PROMPT, schema, kind="poc")
    (call,) = models.calls
    assert set(call) == {"model", "contents", "config"}
    assert call["model"] == "model-x"
    part, text = call["contents"]
    assert part.inline_data.mime_type == "image/png"
    assert part.inline_data.data.startswith(b"\x89PNG") and text == "Read this bill."
    config = call["config"]
    assert config.temperature == 0 and config.response_mime_type == "application/json"
    assert config.response_json_schema == schema


def test_the_sent_image_is_the_masked_preprocessed_png(tmp_path: Path) -> None:
    models = FakeModels(response())
    client, path = make(tmp_path, models)
    item = redacted()
    client.generate(item, PROMPT, {}, kind="poc")
    sent = Image.open(io.BytesIO(models.calls[0]["contents"][0].inline_data.data))
    assert sent.crop((2, 2, 20, 12)).getextrema() == ((0, 0), (0, 0), (0, 0))
    expected = imaging.preprocess(item.image, 3072)
    assert records(path)[0]["masked_sha256"] == expected.sha256


def test_large_images_are_downscaled_to_the_configured_side(tmp_path: Path) -> None:
    models = FakeModels(response())
    client, _ = make(tmp_path, models, max_side=50)
    client.generate(redacted((200, 100)), PROMPT, {}, kind="poc")
    sent = Image.open(io.BytesIO(models.calls[0]["contents"][0].inline_data.data))
    assert sent.size == (50, 25)


# ------------------------------------------------------------------ logging


def test_a_successful_attempt_is_logged_in_full(tmp_path: Path) -> None:
    client, path = make(tmp_path, FakeModels(response()))
    result = client.generate(
        redacted(), PROMPT, gemini_response_schema(), kind="poc", run_id="r1", original_sha256=SHA
    )
    (rec,) = records(path)
    assert result.text == '{"ok":true}' and result.record_id == rec["record_id"]
    assert rec["kind"] == "poc" and rec["outcome"] == "ok" and rec["bill_id"] == "bill1"
    assert rec["model_requested"] == "model-x" and rec["model_version_reported"] == "model-x-001"
    assert rec["prompt_name"] == "poc" and rec["prompt_sha256"] == "1" * 64
    assert rec["rendered_prompt"] == "Read this bill." and rec["raw_response_text"] == '{"ok":true}'
    assert rec["usage"] == {"prompt_tokens": 11, "output_tokens": 5, "total_tokens": 16}
    assert rec["finish_reason"] == "STOP" and rec["mask_count"] == 1
    assert rec["generation_settings"] == {
        "temperature": 0,
        "response_mime_type": "application/json",
    }
    assert rec["cache_key"] == result.cache_key and rec["cache"] == "miss"
    assert rec["original_sha256"] == SHA and rec["redaction_entry_sha256"]
    assert rec["sdk_version"] and rec["response_schema_sha256"]


def test_a_log_record_holds_no_image_bytes_or_key(tmp_path: Path) -> None:
    client, path = make(tmp_path, FakeModels(response()))
    client.generate(redacted(), PROMPT, {}, kind="poc")
    text = path.read_text(encoding="utf-8")
    assert KEY not in text and "PNG" not in text and "base64" not in text.lower()


def api_error(code: int, message: str, status: str) -> Any:
    cls = genai_errors.ServerError if code >= 500 else genai_errors.ClientError
    return cls(code, {"error": {"message": message, "status": status}})


@pytest.mark.parametrize(
    ("error", "outcome", "typed"),
    [
        (api_error(503, "busy", "UNAVAILABLE"), "transient_error", True),
        (api_error(429, "slow", "EXHAUSTED"), "transient_error", True),
        (api_error(400, "bad request", "INVALID"), "model_error", False),
        (api_error(403, "no access", "DENIED"), "model_error", False),
        (TimeoutError("x"), "transient_error", True),
        (ValueError("x"), "model_error", False),
    ],
)  # fmt: skip
def test_errors_are_classified_logged_and_sanitized(
    tmp_path: Path, error: BaseException, outcome: str, typed: bool
) -> None:
    client, path = make(tmp_path, FakeModels(error=error))
    with pytest.raises(ModelError) as info:
        client.generate(redacted(), PROMPT, {}, kind="poc")
    assert isinstance(info.value, TransientModelError) is typed
    (rec,) = records(path)
    assert rec["outcome"] == outcome and rec["raw_response_text"] is None
    assert rec["error_class"] == type(error).__name__
    assert KEY not in json.dumps(rec) and KEY not in str(info.value)


def test_an_error_that_echoes_the_key_is_scrubbed(tmp_path: Path) -> None:
    leaky = genai_errors.ClientError(
        400, {"error": {"message": f"bad key {KEY} in request", "status": "INVALID"}}
    )
    client, path = make(tmp_path, FakeModels(error=leaky))
    with pytest.raises(ModelError) as info:
        client.generate(redacted(), PROMPT, {}, kind="poc")
    assert KEY not in str(info.value) and KEY not in path.read_text(encoding="utf-8")
    assert info.value.__cause__ is None  # the raw SDK error (with its payload) is not chained


def test_a_status_code_is_recorded(tmp_path: Path) -> None:
    error = genai_errors.ServerError(500, {"error": {"message": "oops", "status": "INTERNAL"}})
    client, path = make(tmp_path, FakeModels(error=error))
    with pytest.raises(TransientModelError) as info:
        client.generate(redacted(), PROMPT, {}, kind="poc")
    assert info.value.http_status == 500 and records(path)[0]["http_status"] == 500


@pytest.mark.parametrize(
    "bad",
    [response(finish="SAFETY"), response(block="SAFETY"), response(finish="PROHIBITED_CONTENT")],
)
def test_a_safety_block_is_recorded_as_blocked(tmp_path: Path, bad: Any) -> None:
    client, path = make(tmp_path, FakeModels(bad))
    with pytest.raises(ModelError, match="blocked"):
        client.generate(redacted(), PROMPT, {}, kind="poc")
    assert records(path)[0]["outcome"] == "blocked"


@pytest.mark.parametrize("text", [None, ""])
def test_an_empty_response_is_an_error(tmp_path: Path, text: str | None) -> None:
    client, path = make(tmp_path, FakeModels(response(text=text)))
    with pytest.raises(ModelError, match="no text"):
        client.generate(redacted(), PROMPT, {}, kind="poc")
    assert records(path)[0]["outcome"] == "model_error"


def test_each_attempt_writes_one_record_and_there_is_no_hidden_retry(tmp_path: Path) -> None:
    error = genai_errors.ServerError(503, {"error": {"message": "busy", "status": "X"}})
    models = FakeModels(error=error)
    client, path = make(tmp_path, models)
    for attempt in (1, 2):
        with pytest.raises(TransientModelError):
            client.generate(
                redacted(), PROMPT, {}, kind="poc", bill_request_id="req", attempt=attempt
            )
    assert len(models.calls) == 2
    assert [r["attempt"] for r in records(path)] == [1, 2]
    assert {r["bill_request_id"] for r in records(path)} == {"req"}


# --------------------------------------------------------------- discovery and setup


def test_list_models_returns_only_generate_content_models_sorted(tmp_path: Path) -> None:
    client, _ = make(tmp_path, FakeModels())
    assert [m.name for m in client.list_models()] == ["a-pro", "b-flash"]
    assert client.list_models()[1].input_token_limit == 10


def test_list_models_errors_are_sanitized(tmp_path: Path) -> None:
    error = genai_errors.ClientError(
        401, {"error": {"message": f"key {KEY} rejected", "status": "UNAUTHENTICATED"}}
    )
    client, _ = make(tmp_path, FakeModels(error=error))
    with pytest.raises(ModelError) as info:
        client.list_models()
    assert KEY not in str(info.value)


def test_the_real_sdk_client_is_built_with_sdk_retries_off() -> None:
    sdk = gemini_client.build_sdk_client(KEY, timeout_ms=1234)
    options = sdk._api_client._http_options
    assert options.retry_options is not None and options.retry_options.attempts == 1
    assert options.timeout == 1234


def test_installed_sdk_accepts_the_parameters_we_use() -> None:
    from google import genai
    from google.genai import types

    assert genai.__version__ == "3.7.0"
    fields = types.GenerateContentConfig.model_fields
    assert {"temperature", "response_mime_type", "response_json_schema"} <= set(fields)
    config = types.GenerateContentConfig(
        temperature=0, response_mime_type="application/json",
        response_json_schema=gemini_response_schema(),
    )  # fmt: skip
    assert config.temperature == 0


def test_the_client_module_never_logs_the_key_type_in_reprs() -> None:
    assert KEY not in repr(settings())


def test_load_prompt_parses_the_header_and_hashes_the_file(tmp_path: Path) -> None:
    path = tmp_path / "p.md"
    path.write_text("---\nname: p\nversion: p-v1\nstage: 1\n---\n\nBody text.\n", encoding="utf-8")
    prompt = load_prompt(path)
    assert (prompt.name, prompt.version, prompt.text) == ("p", "p-v1", "Body text.")
    assert prompt.sha256 == sha256_hex(path.read_text(encoding="utf-8"))
    path.write_text("no header", encoding="utf-8")
    with pytest.raises(ModelError):
        load_prompt(path)


def test_request_key_matches_generate_and_sends_nothing(tmp_path: Path) -> None:
    models = FakeModels(response())
    log = InteractionLog(tmp_path / "llm.jsonl", secrets=[KEY])
    client = GeminiClient(settings(), log, SimpleNamespace(models=models))
    schema = gemini_response_schema()
    key = client.request_key(redacted(), PROMPT, schema, SHA)
    assert models.calls == [] and not (tmp_path / "llm.jsonl").exists()
    assert (
        client.generate(redacted(), PROMPT, schema, kind="poc", original_sha256=SHA).cache_key
        == key
    )


def test_a_failed_attempt_carries_its_record_id(tmp_path: Path) -> None:
    models = FakeModels(error=genai_errors.ServerError(503, {"error": {"message": "busy"}}))
    log_path = tmp_path / "llm.jsonl"
    client = GeminiClient(settings(), InteractionLog(log_path), SimpleNamespace(models=models))
    with pytest.raises(TransientModelError) as info:
        client.generate(redacted(), PROMPT, gemini_response_schema(), kind="poc")
    logged = json.loads(log_path.read_text(encoding="utf-8"))
    assert info.value.record_id == logged["record_id"]


def _api_error(header: str | None = None, body_delay: str | None = None) -> genai_errors.APIError:
    error: dict[str, Any] = {"message": "busy"}
    if body_delay is not None:
        error["details"] = [
            {"@type": "x.googleapis.com/google.rpc.RetryInfo", "retryDelay": body_delay}
        ]
    response = SimpleNamespace(headers={"Retry-After": header} if header else {})
    return genai_errors.ServerError(503, {"error": error}, response)


@pytest.mark.parametrize(
    ("header", "body_delay", "expected"),
    [
        ("7", None, 7.0),
        ("0.5", None, 0.5),
        ("-3", None, 0.0),
        (None, "34s", 34.0),
        (None, "0.25s", 0.25),
        ("9", "34s", 9.0),  # the header wins
        ("garbage", "5s", 5.0),  # an unusable header falls through to the body
        ("garbage", "soon", None),
        (None, None, None),
        ("nan", None, None),
    ],
)
def test_retry_delay_reads_the_header_then_the_body(
    header: str | None, body_delay: str | None, expected: float | None
) -> None:
    assert gemini_client.retry_delay(_api_error(header, body_delay)) == expected


def test_retry_delay_accepts_an_http_date_and_odd_errors() -> None:
    soon = format_datetime(datetime.now(UTC) + timedelta(seconds=30), usegmt=True)
    delay = gemini_client.retry_delay(_api_error(soon))
    assert delay is not None and 20 <= delay <= 31
    assert gemini_client.retry_delay(ValueError("no response")) is None
    assert gemini_client.retry_delay(genai_errors.ServerError(503, "text body")) is None


def test_a_transient_error_carries_the_requested_delay(tmp_path: Path) -> None:
    client = GeminiClient(
        settings(),
        InteractionLog(tmp_path / "llm.jsonl"),
        SimpleNamespace(models=FakeModels(error=_api_error("11"))),
    )
    with pytest.raises(TransientModelError) as info:
        client.generate(redacted(), PROMPT, gemini_response_schema(), kind="poc")
    assert info.value.retry_after == 11.0 and info.value.http_status == 503


@pytest.mark.parametrize(
    ("code", "quota_id", "expected"),
    [
        (429, "GenerateRequestsPerDayPerProjectPerModel-FreeTier", True),
        (429, "DailyRequestLimit", True),
        (429, "GenerateRequestsPerMinutePerProjectPerModel", False),
        (503, "GenerateRequestsPerDayPerProjectPerModel", False),
    ],
)
def test_daily_quota_is_detected_only_from_structured_429_details(
    code: int, quota_id: str, expected: bool
) -> None:
    details = [
        {
            "@type": "type.googleapis.com/google.rpc.QuotaFailure",
            "violations": [{"quotaId": quota_id}],
        }
    ]
    error = genai_errors.APIError(code, {"error": {"message": "per day", "details": details}})
    assert gemini_client.is_daily_quota_exhausted(error) is expected


def test_a_429_without_quota_details_or_with_odd_details_is_not_daily() -> None:
    plain = genai_errors.APIError(429, {"error": {"message": "exceeded your daily quota"}})
    odd = genai_errors.APIError(429, {"error": {"details": ["x", {"violations": 3}]}})
    assert not gemini_client.is_daily_quota_exhausted(plain)
    assert not gemini_client.is_daily_quota_exhausted(odd)
    assert not gemini_client.is_daily_quota_exhausted(ValueError("no code"))


# ----------------------------------------------------------- sanitized 429 diagnostics

CANARY = "CANARY-EXTRACTED-VALUE-123"


def quota_error(
    violation: dict[str, Any], *, code: int = 429, retry: str | None = "17s"
) -> genai_errors.APIError:
    """A synthetic 429 body that also carries data the log must never keep."""
    details: list[dict[str, Any]] = [
        {"@type": "type.googleapis.com/google.rpc.QuotaFailure", "violations": [violation]},
        {"@type": "type.googleapis.com/google.rpc.Help", "links": [{"url": CANARY}]},
        {"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": CANARY},
    ]
    if retry is not None:
        details.append({"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": retry})
    body = {"error": {"message": f"quota text {CANARY}", "status": "RESOURCE_EXHAUSTED",
                      "details": details}}  # fmt: skip
    return genai_errors.APIError(code, body)


DAILY = {
    "quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier",
    "quotaMetric": "generativelanguage.googleapis.com/generate_content_free_tier_requests",
    "quotaDimensions": {"model": "gemini-3.8-flash", "location": "global"},
    "description": CANARY,
}


def test_quota_diagnostics_keeps_only_the_four_named_fields() -> None:
    found = gemini_client.quota_diagnostics(quota_error(DAILY))
    assert found == {
        "violations": [
            {
                "quotaId": DAILY["quotaId"],
                "quotaMetric": DAILY["quotaMetric"],
                "quotaDimensions": {"model": "gemini-3.8-flash", "location": "global"},
            }
        ],
        "retry_delay_seconds": 17.0,
    }
    assert CANARY not in json.dumps(found)


def test_quota_diagnostics_is_empty_without_a_429_or_without_details() -> None:
    assert gemini_client.quota_diagnostics(quota_error(DAILY, code=503)) == {}
    assert gemini_client.quota_diagnostics(ValueError("x")) == {}
    assert gemini_client.quota_diagnostics(genai_errors.APIError(429, {"error": {}})) == {}
    assert gemini_client.quota_diagnostics(genai_errors.APIError(429, "text body")) == {}
    delay_only = gemini_client.quota_diagnostics(
        genai_errors.APIError(429, {"error": {"details": [{
            "@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "3s"}]}})
    )  # fmt: skip
    assert delay_only == {"retry_delay_seconds": 3.0}


def test_quota_diagnostics_drops_odd_and_oversized_values() -> None:
    odd = {
        "quotaId": 5,
        "quotaMetric": "m" * 500,
        "quotaDimensions": {"model": 7, "a" * 300: "v", 9: "x", "ok": "y" * 500},
    }
    (kept,) = gemini_client.quota_diagnostics(quota_error(odd, retry=None))["violations"]
    assert "quotaId" not in kept and len(kept["quotaMetric"]) == gemini_client.QUOTA_TEXT_CHARS
    dims = kept["quotaDimensions"]
    assert set(dims) == {"a" * gemini_client.QUOTA_TEXT_CHARS, "ok"}
    assert all(len(v) <= gemini_client.QUOTA_TEXT_CHARS for v in dims.values())
    many = {**DAILY, "quotaDimensions": {f"k{i}": "v" for i in range(40)}}
    dims = gemini_client.quota_diagnostics(quota_error(many))["violations"][0]["quotaDimensions"]
    assert len(dims) == gemini_client.QUOTA_MAX_DIMENSIONS
    assert gemini_client.quota_diagnostics(quota_error({"description": CANARY})) == {
        "retry_delay_seconds": 17.0
    }


def test_a_daily_429_logs_the_diagnostics_and_keeps_its_classification(tmp_path: Path) -> None:
    client, path = make(tmp_path, FakeModels(error=quota_error(DAILY)))
    with pytest.raises(ModelError) as info:
        client.generate(redacted(), PROMPT, gemini_response_schema(), kind="poc")
    assert not isinstance(info.value, TransientModelError)  # classification unchanged
    (record,) = records(path)
    assert record["outcome"] == "model_error" and record["http_status"] == 429
    assert record["error_message"] == "APIError: daily quota exhausted"
    assert record["quota_details"]["violations"][0]["quotaId"] == DAILY["quotaId"]
    assert record["quota_details"]["retry_delay_seconds"] == 17.0


def test_a_minute_429_is_still_transient_and_logs_the_diagnostics(tmp_path: Path) -> None:
    minute = {"quotaId": "GenerateRequestsPerMinutePerProjectPerModel-FreeTier"}
    client, path = make(tmp_path, FakeModels(error=quota_error(minute, retry="9s")))
    with pytest.raises(TransientModelError) as info:
        client.generate(redacted(), PROMPT, gemini_response_schema(), kind="poc")
    assert info.value.retry_after == 9.0
    (record,) = records(path)
    assert record["outcome"] == "transient_error"
    assert record["quota_details"] == {"violations": [minute], "retry_delay_seconds": 9.0}
    assert CANARY not in json.dumps(record["quota_details"])


def test_other_errors_and_successes_log_no_quota_details(tmp_path: Path) -> None:
    client, path = make(tmp_path, FakeModels(error=quota_error(DAILY, code=503)))
    with pytest.raises(ModelError):
        client.generate(redacted(), PROMPT, gemini_response_schema(), kind="poc")
    client, ok_path = make(tmp_path / "ok", FakeModels(result=response()))
    client.generate(redacted(), PROMPT, gemini_response_schema(), kind="poc")
    assert records(path)[0]["quota_details"] == {}
    assert records(ok_path)[0]["quota_details"] == {}


def test_the_logged_429_holds_no_raw_body_key_or_image_data(tmp_path: Path) -> None:
    leaky = {**DAILY, "quotaDimensions": {"model": f"x {KEY}"}}
    client, path = make(tmp_path, FakeModels(error=quota_error(leaky)))
    with pytest.raises(ModelError):
        client.generate(redacted(), PROMPT, gemini_response_schema(), kind="poc")
    text = path.read_text(encoding="utf-8")
    assert CANARY not in text and KEY not in text  # raw body and key never reach the log
    assert "[REDACTED:secret]" in text  # a key-shaped dimension value is scrubbed by the log
    assert "base64" not in text.lower() and "PNG" not in text


def test_a_failing_diagnostics_helper_never_masks_the_original_error(tmp_path: Path) -> None:
    def hostile_items() -> Any:
        raise RuntimeError("headers exploded")

    error = quota_error(DAILY)  # a daily 429 is classified without reading the headers
    error.response = SimpleNamespace(headers=SimpleNamespace(items=hostile_items))
    with pytest.raises(RuntimeError):  # the helper really does raise on this error
        gemini_client.quota_diagnostics(error)
    client, path = make(tmp_path, FakeModels(error=error))
    with pytest.raises(ModelError) as info:
        client.generate(redacted(), PROMPT, gemini_response_schema(), kind="poc")
    assert not isinstance(info.value, (RuntimeError, TransientModelError))
    assert str(info.value) == "APIError: daily quota exhausted"  # classification unchanged
    (record,) = records(path)
    assert record["quota_details"] == {}
    assert record["outcome"] == "model_error" and record["http_status"] == 429
