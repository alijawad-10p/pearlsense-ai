"""Free-form answer tests (SPEC §9.3, §18.2): a fake SDK, never the network or an image."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from factories import make_bill
from google.genai import errors as genai_errors
from test_answers import rows

import answers
from answers import (
    FreeformAnswer,
    FreeformError,
    answer_all,
    answer_freeform,
    build_facts,
    load_freeform_prompt,
    render_freeform_context,
)
from checks import CheckResult, run_checks
from config import ConfigError, ModelError, Settings
from gemini_client import GeminiClient
from interaction_log import InteractionLog
from normalize import normalize
from schemas import ExtractedBill, NormalizedBill

KEY = "AIza" + "x" * 35


def ok(text: str | None = "The bill is PKR 2,000.") -> SimpleNamespace:
    return SimpleNamespace(
        text=text,
        model_version="m-001",
        candidates=[SimpleNamespace(finish_reason=SimpleNamespace(name="STOP"))],
        prompt_feedback=None,
        usage_metadata=None,
    )


class FakeModels:
    """Plays a script: each item is a response or an exception to raise."""

    def __init__(self, *script: Any) -> None:
        self.script = list(script)
        self.calls: list[dict[str, Any]] = []

    def generate_content(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        item = self.script.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item


def client(tmp_path: Path, models: FakeModels) -> tuple[GeminiClient, Path]:
    path = tmp_path / "llm.jsonl"
    sdk = SimpleNamespace(models=models)
    settings = Settings("google", "model-x", KEY, 3072, "")
    return GeminiClient(settings, InteractionLog(path, secrets=[KEY]), sdk), path


def records(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def bundle(
    **fields: Any,
) -> tuple[ExtractedBill, NormalizedBill, dict[str, str], list[CheckResult]]:
    fields.setdefault("history", rows())
    fields.setdefault("units_consumed", "20")
    fields.setdefault("current_bill", "2000")
    bill = make_bill(**fields)
    norm = normalize(bill)
    return bill, norm, answer_all(bill, norm), run_checks(bill, norm)


def ask(tmp_path: Path, models: FakeModels, question: str = "Why is my bill high?") -> Any:
    bill, norm, standard, checks = bundle()
    gemini, _ = client(tmp_path, models)
    return answer_freeform(question, bill, norm, standard, checks, gemini, sleep=lambda _: None)


# ------------------------------------------------------------------ facts table


def test_facts_table_is_calculated_from_the_bill() -> None:
    units: list[str | None] = [
        "100",
        "101",
        "200",
        "250",
        "300",
        "301",
        "5",
        None,
        "50",
        "60",
        "7",
        "8",
    ]
    bill = make_bill(
        history=rows(units),
        current_bill="1000",
        payable_within_due_date="1100",
        payable_after_due_date="1200",
        taxes=[
            {"type": "gst", "label": "GST", "amount": "150"},
            {"type": "other_tax", "label": "X", "amount": "50"},
        ],
        charges=[
            {"type": "energy", "label": "E1", "amount": "400", "units": None, "rate": None},
            {"type": "energy", "label": "E2", "amount": "100", "units": None, "rate": None},
            {"type": "fixed", "label": "F", "amount": "75", "units": None, "rate": None},
        ],
        late_tiers=[
            {"window": "after", "date_from": "2026-10-13", "date_to": None, "surcharge": "100",
             "percent": None, "payable": "1200"}
        ],
    )  # fmt: skip
    facts = build_facts(bill, normalize(bill))
    assert facts["tax_share_of_current_bill_percent"] == "20.0"
    assert facts["charges_by_type"] == {"energy": "500", "fixed": "75"}
    assert facts["payable"]["within_due_date"] == "1100"
    assert facts["payable"]["late_tiers"][0]["payable"] == "1200"
    w12 = facts["w12_units"]
    assert (w12["minimum"], w12["maximum"], w12["months_with_units"]) == ("5", "301", 11)
    assert w12["maximum_months"] == ["2026-02"] and w12["minimum_months"] == ["2026-03"]
    assert w12["average"] == "125.6"
    above = facts["w12_months_above"]
    assert above["100"] == [
        "2025-10",
        "2025-11",
        "2025-12",
        "2026-01",
        "2026-02",
    ]  # 100 is not above
    assert above["200"] == ["2025-12", "2026-01", "2026-02"] and above["300"] == ["2026-02"]


def test_facts_are_null_not_guessed_when_the_bill_lacks_them() -> None:
    bill = make_bill(history=[], current_bill=None, taxes=[])
    facts = build_facts(bill, normalize(bill))
    assert facts["tax_share_of_current_bill_percent"] is None
    assert facts["charges_by_type"] == {} and facts["payable"]["late_tiers"] == []
    assert facts["w12_units"]["average"] is None and facts["w12_units"]["maximum"] is None
    assert facts["w12_months_above"] == {"100": [], "200": [], "300": []}
    assert (
        build_facts(
            make_bill(current_bill="0", taxes=[{"type": "gst", "label": "G", "amount": "5"}]),
            normalize(make_bill()),
        )["tax_share_of_current_bill_percent"]
        is None
    )  # a zero bill has no share


# ------------------------------------------------------------------ context


def test_context_has_only_the_five_sections_built_from_validated_objects() -> None:
    bill, norm, standard, checks = bundle()
    text = render_freeform_context("  Why is my bill high? ", bill, norm, standard, checks)
    heads = [
        "QUESTION", "BILL (JSON)", "STANDARD ANSWERS (Q1 to Q12)", "CHECK FLAGS (JSON)",
        "FACTS (JSON)",
    ]  # fmt: skip
    positions = [text.index(h + ("\n" if h == "QUESTION" else "")) for h in heads]
    assert positions == sorted(positions)
    assert "QUESTION\nWhy is my bill high?\n" in text  # trimmed
    assert bill.model_dump_json() in text
    assert all(f'"Q{n}"' in text for n in range(1, 13))
    assert "png" not in text.lower() and "base64" not in text.lower()


def test_context_lists_flagged_checks_and_normalization_flags_only() -> None:
    bill, norm, standard, _ = bundle()
    checks = [CheckResult("C1", "pass", "fine"), CheckResult("C2", "flag", "a != b"),
              CheckResult("C3", "n/a", "not printed")]  # fmt: skip
    text = render_freeform_context("q", bill, norm, standard, checks)
    assert '"flagged_checks": [{"id": "C2", "detail": "a != b"}]' in text
    assert '"checks_passed": 1' in text and "fine" not in text and "not printed" not in text


@pytest.mark.parametrize("bad", ["", "   \n", "x" * (answers.MAX_QUESTION_CHARS + 1)])
def test_a_bad_question_is_refused_before_any_request(tmp_path: Path, bad: str) -> None:
    models = FakeModels(ok())
    with pytest.raises(FreeformError):
        ask(tmp_path, models, bad)
    assert models.calls == []
    assert not (tmp_path / "llm.jsonl").exists()
    assert ask(tmp_path, FakeModels(ok()), "x" * answers.MAX_QUESTION_CHARS).text


# ------------------------------------------------------------------ the answer


def test_a_normal_answer_is_text_only_and_logged_as_freeform(tmp_path: Path) -> None:
    models = FakeModels(ok("  Your bill is PKR 2,000.\n"))
    gemini, path = client(tmp_path, models)
    bill, norm, standard, checks = bundle()
    prompt = load_freeform_prompt()
    result = answer_freeform("What is my bill?", bill, norm, standard, checks, gemini)
    assert result == FreeformAnswer(
        "Your bill is PKR 2,000.", "freeform-v2", prompt.sha256, result.record_id
    )
    (call,) = models.calls
    sent = call["contents"]
    assert len(sent) == 1 and isinstance(sent[0], str)  # text only: no image part
    assert sent[0] == f"{prompt.text}\n\n" + render_freeform_context(
        "What is my bill?", bill, norm, standard, checks
    )
    assert call["config"].temperature == 0 and call["config"].response_mime_type == "text/plain"
    assert call["config"].response_json_schema is None
    (record,) = records(path)
    assert record["kind"] == "freeform" and record["outcome"] == "ok"
    assert record["record_id"] == result.record_id and record["prompt_version"] == "freeform-v2"
    assert record["masked_sha256"] == "" and record["original_sha256"] == ""
    assert record["cache"] == "miss" and record["cache_key"] == ""
    assert "What is my bill?" in record["rendered_prompt"]  # local log only


def test_missing_information_still_gets_an_answer_request_with_nulls(tmp_path: Path) -> None:
    bill, norm, standard, checks = bundle(history=[], units_consumed=None, current_bill=None)
    models = FakeModels(ok("The bill doesn't show that, so I can't say."))
    gemini, _ = client(tmp_path, models)
    result = answer_freeform("What is the tax share?", bill, norm, standard, checks, gemini)
    assert result.text.startswith("The bill doesn't show")
    sent = models.calls[0]["contents"][0]
    assert '"tax_share_of_current_bill_percent": null' in sent and '"current_bill":null' in sent


def test_the_answer_is_never_cached_or_written_to_a_file(tmp_path: Path) -> None:
    ask(tmp_path, FakeModels(ok()))
    assert [p.name for p in tmp_path.iterdir()] == ["llm.jsonl"]


# ------------------------------------------------------------------ failures


def busy(code: int = 503) -> genai_errors.APIError:
    return genai_errors.ServerError(code, {"error": {"message": "busy", "status": "X"}})


def test_a_transient_error_is_retried_and_the_attempts_are_linked(tmp_path: Path) -> None:
    models = FakeModels(busy(), ok("done"))
    gemini, path = client(tmp_path, models)
    bill, norm, standard, checks = bundle()
    waits: list[float] = []
    result = answer_freeform("q?", bill, norm, standard, checks, gemini, sleep=waits.append)
    assert result.text == "done" and waits == [2.0]
    first, second = records(path)
    assert (first["outcome"], first["attempt"]) == ("transient_error", 1)
    assert (second["outcome"], second["attempt"]) == ("ok", 2)
    assert second["parent_record_id"] == first["record_id"]
    assert second["bill_request_id"] != "" and len(models.calls) == 2


def test_transient_errors_stop_after_the_section_9_6_bound(tmp_path: Path) -> None:
    models = FakeModels(busy(), busy(), busy())
    gemini, path = client(tmp_path, models)
    bill, norm, standard, checks = bundle()
    waits: list[float] = []
    with pytest.raises(ModelError, match="gave up after 3 attempts"):
        answer_freeform("q?", bill, norm, standard, checks, gemini, sleep=waits.append)
    assert waits == [2.0, 4.0] and len(models.calls) == 3 and len(records(path)) == 3


def test_a_blocked_empty_or_daily_quota_response_is_not_retried(tmp_path: Path) -> None:
    blocked = SimpleNamespace(
        text=None, model_version=None, usage_metadata=None,
        candidates=[SimpleNamespace(finish_reason=SimpleNamespace(name="SAFETY"))],
        prompt_feedback=None,
    )  # fmt: skip
    daily = genai_errors.ClientError(
        429,
        {"error": {"message": "q", "status": "R", "details": [{
            "@type": "type.googleapis.com/google.rpc.QuotaFailure",
            "violations": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}],
        }]}},
    )  # fmt: skip
    for script in (blocked, ok(None), ok("   "), daily):
        models = FakeModels(script)
        with pytest.raises(ModelError):
            ask(tmp_path, models)
        assert len(models.calls) == 1


def test_an_unwritten_prompt_is_refused(tmp_path: Path) -> None:
    placeholder = tmp_path / "freeform.md"
    placeholder.write_text(
        "---\nname: freeform\nversion: freeform-v0\nstage: 0\n---\n\nNOT YET WRITTEN.\n",
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="placeholder"):
        load_freeform_prompt(placeholder)


def test_the_written_prompt_names_the_sections_the_context_provides() -> None:
    prompt = load_freeform_prompt()
    assert prompt.version == "freeform-v2" and prompt.name == "freeform"
    for heading in ("QUESTION", "BILL (JSON)", "STANDARD ANSWERS", "CHECK FLAGS", "FACTS"):
        assert heading in prompt.text
    for rule in ("computed by the model", "Estimate:", "doesn't show", "identifier", "English"):
        assert rule in prompt.text


def test_the_prompt_does_not_attribute_calculated_facts_to_the_model() -> None:
    """Facts and standard answers are calculated by code; only the model's own arithmetic is
    labelled as model-computed, and a calculated figure is not an estimate."""
    text = load_freeform_prompt().text
    assert "calculated by code" in text and "not by you" in text
    assert "Never put this label on a figure taken from BILL, STANDARD ANSWERS or FACTS" in text
    assert "A calculated figure from the data is not an estimate" in text
    assert text.count("(computed by the model)") == 1  # one rule, for the model's own figures


def test_the_question_cap_and_w12_window_are_documented_implementation_decisions() -> None:
    assert answers.MAX_QUESTION_CHARS == 500
    assert "Implementation decision" in (answers.build_facts.__doc__ or "")
    source = Path(answers.__file__).read_text(encoding="utf-8")
    assert "Implementation decision: the SPEC states no maximum question length" in source


def test_plain_text_strips_list_markers_and_emphasis() -> None:
    from answers import plain_text

    raw = "- First point\n* **Second** point\n1. Third\n• Fourth"
    assert plain_text(raw) == "First point Second point Third Fourth"


def test_prompt_v2_is_plain_and_flag_aware() -> None:
    text = load_freeform_prompt().text
    assert "no bold or other markdown" in text and "CR after an amount means a credit" in text
    assert "CHECK FLAGS lists a flagged check" in text


def test_context_facts_amounts_are_preformatted() -> None:
    import json as _json

    from answers import _pretty_facts

    facts = {
        "payable": {
            "within_due_date": "1234.5",
            "after_due_date": None,
            "late_tiers": [{"window": "w", "surcharge": "10", "payable": "1244.5"}],
        },
        "charges_by_type": {"energy": "1000"},
    }
    out = _pretty_facts(facts)
    assert out["payable"]["within_due_date"] == "PKR 1,234.50"
    assert out["payable"]["late_tiers"][0]["surcharge"] == "PKR 10"
    assert out["charges_by_type"] == {"energy": "PKR 1,000"}
    _json.dumps(out)
