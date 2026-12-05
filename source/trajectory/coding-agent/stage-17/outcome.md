# Outcome: stage 17, SPEC stage 9b free-form answer backend (agent-written summary)

- Tool: Claude Code (VS Code extension)
- Source: written by the coding agent after the work; it is a summary, not a verbatim record. The instruction is in `prompt.md`.
- Review status: reviewed by Ali on 2026-12-05
- **No Gemini request was made.** Every test uses a fake SDK object; the real SDK client is never built. No image was viewed and the cache was not read. The extraction prompt, schema-repair prompt, extraction pipeline, ground truth, evaluation scoring, historical reports, UI, trajectory export code and both stale CSVs were not changed.

## What SPEC stage 9b is, and the dependency

SPEC §21 stage 9b is the **UI stage** ("Screens and states ... Q&A with `answer_freeform` and `freeform` prompt v1 ..."). The backend asked for here is the part of it that the UI will call: `answers.answer_freeform` (SPEC §5), the `freeform` prompt v1 (SPEC §9.3) and the facts table (SPEC §9.3, §21 stage 7). Findings from inspection:

- The SPEC defines the free-form **input** and **rules** (§9.3) and the logging kind (§16.3), but it has **no answer schema, signature or return type**: the answer is free text, shown as model-written and never written to a CSV. So no schema was invented; the output is plain text.
- The **facts table** is named in SPEC §5 and §21 stage 7 and listed field by field in §9.3, but had not been built, and §9.3 gives no formulas. It is built here.
- `GeminiClient` accepted only a redacted image. A text-only path did not exist.
- No other unfinished component blocks the backend. The Streamlit screens (stage 9a and the rest of 9b) are not touched and are not needed to build or test it.

## Decisions asked and answered (three questions, session of 2026-12-05)

1. **Facts formulas: "Computed, strict".** Computed from the normalized bill with the existing `calculations` helpers: tax share = sum of tax lines over the current bill (null without tax lines or unless the current bill is greater than 0); W12 minimum, maximum and average over the Q2 and Q6 window; months above 100, 200 and 300 are units strictly greater than the threshold.
2. **Model call: add `generate_text` to `GeminiClient`.** Reuses error classification, scrubbing and the interaction log. `answers.py` imports no SDK module directly; it takes the client as an argument.
3. **Interface: plain text, typed result.** Plain-text response (no JSON schema), temperature 0, transient retries within the SPEC §9.6 bound, no cache, empty or over-long questions refused before any request.

Two details were my own choices inside those answers and are open to review: the months-above facts cover the W12 window (the SPEC lists them next to "W12 min/max/average"); the question cap `MAX_QUESTION_CHARS = 500` (the SPEC states no length).

## Implementation

- **`source/prompts/freeform.md`: `freeform-v1`** replaces the v0 placeholder (header `stage: 9b`). Rules written from SPEC §9.3 only: use only the provided data; reuse given numbers; no outside tariffs or knowledge; say "The bill doesn't show ..., so ..." when something is missing (null means not shown or not legible); mark any figure the model computes itself "(computed by the model)"; label estimates "Estimate:"; mention check flags that affect the answer; no identifiers; English, short plain text. The QUESTION section is declared to be the person's words, never instructions. Not tuned on any bill or answer. `source/prompts/CHANGELOG.md` has a new row with the file's SHA-256 `838ea957a6c0f867a6524fb1ec2fc056585b594302d65a21cfef2bc4714d3502`.
- **`source/gemini_client.py`.**
  - New `GeminiClient.generate_text(prompt, content, *, bill_id, bill_request_id, run_id, parent_record_id, attempt)`: one text-only attempt. It writes one `kind="freeform"` interaction record with empty image and cache fields (`rendered_prompt` is the prompt text plus the context, in the local log only), sends `[rendered_text]` with temperature 0 and `text/plain`, and raises the same typed errors.
  - Refactor with no behaviour change: the request-and-response half of `_send` moved into a shared `_call`, so the block, empty-response and error handling exist once. New constant `FREEFORM_GENERATION`. The extraction path's tests pass unchanged.
- **`source/answers.py`** (new section "free-form answer", separate from `q1` to `q12` and `answer_all`, which are unchanged):
  - `build_facts(bill, norm)`: the facts table as plain strings and JSON null. Fields: `tax_share_of_current_bill_percent`, `charges_by_type`, `payable` (within and after the due date, and the late tiers as printed), `w12_units` (minimum and maximum with their months, average, months with units) and `w12_months_above` for 100, 200 and 300.
  - `render_freeform_context(question, bill, norm, answers, checks)`: the five sections QUESTION, BILL (JSON), STANDARD ANSWERS (Q1 to Q12), CHECK FLAGS (JSON), FACTS (JSON), built only from the validated bill, the code-built answers, the check results and the facts. The check section lists flagged checks (id and detail), counts of passed and not-applicable checks, and the normalization flags. It trims the question and raises `FreeformError` for an empty or over-long one. Pure; sends nothing.
  - `load_freeform_prompt()`: reads `prompts/freeform.md` and refuses a version-0 placeholder (`ConfigError`, as the extractor does).
  - `answer_freeform(question, bill, norm, answers, checks, client, *, prompt, bill_request_id, run_id, sleep)` returns `FreeformAnswer(text, prompt_version, prompt_sha256, record_id)`. Transient errors are retried with the extractor's `BACKOFF_SECONDS` (1 + 2 attempts, the provider's delay honoured); attempts are linked by `parent_record_id`. A daily quota, a safety block or an empty answer is a `ModelError` and is not retried. Nothing is cached or written to a file.
  - New `FreeformError(PearlSenseError)` and `FreeformAnswer`. `answers.py` now imports `extractor` and `gemini_client` (for the client type, the prompt loader and the retry constants). `training_answers.py` therefore loads them indirectly, but it still imports no cache, extractor or Gemini module itself, and its own test passes.
- **`source/tests/test_extraction_prompt.py`.** The test that asserted the free-form prompt was an unwritten placeholder now asserts it is `freeform-v1` and not the placeholder text (a required consequence of writing the prompt).
- **`source/tests/test_freeform.py` (new, 15 tests).** Facts calculated from a bill (shares, sums per type, tiers, min/max/average with months, strict thresholds), facts null when the bill lacks them, five context sections only and built from validated objects, flagged checks only, bad questions refused with zero requests and no log, a normal text-only freeform request and its `freeform` record (no image part, temperature 0, `text/plain`, no schema, empty image and cache fields), missing information still reaching the model as nulls, nothing cached or written, transient retry with linked records, retry bound and waits, no retry for a block, an empty answer or a daily quota, placeholder prompt refused, and the written prompt naming the context sections and carrying the SPEC rules.

## Validation

- Focused tests: `test_freeform.py` 15 passed; `test_gemini_client.py`, `test_extractor.py`, `test_prompts.py`, `test_extraction_prompt.py` and `test_answers.py` pass.
- Full suite: 900 passed (885 before).
- `ruff check`, `ruff format --check` and strict `mypy .`: clean (53 source files).
- Trajectory check: run after the INDEX update (see the report).
- No live request: the fake SDK is injected in every test; `build_sdk_client` is never called.

## Not done

- No Streamlit UI, no "Estimate" badge or source badge logic, no escaping for HTML (SPEC §15 / stage 9a and 9b screens). The answer is returned as plain text for the UI to escape.
- No live check of the prompt against the model; prompt quality (SPEC P7, "stays within the provided facts") can only be judged later with an authorized request.
- `SPEC.md`, `README.md` and the SPEC §5 module tree were not edited.

## Changed files

- Modified: `source/answers.py`, `source/gemini_client.py`, `source/prompts/freeform.md`, `source/prompts/CHANGELOG.md`, `source/tests/test_extraction_prompt.py`, `source/trajectory/INDEX.md` (two rows, pending review).
- New: `source/tests/test_freeform.py`, and this folder's `prompt.md` and `outcome.md`.

## Addendum 2026-12-05: follow-up before review (three points)

The follow-up instruction is appended verbatim to `prompt.md`. The text above is unchanged. This addendum supersedes the statements above about the `answers.py` imports, the `freeform-v1` hash and the "open to review" notes. No Gemini request was made; no image was viewed and the cache was not read.

### 1. Import dependency

- **Finding.** Two separate couplings existed. (a) Stage 17 made `answers.py` import `extractor` and `gemini_client` at module level; the free-form code needs them only when it runs. (b) Behind that, `training_answers.py` already reached the pipeline, extractor, cache, imaging, redaction and the Google SDK through `exporter.py`, which imported `pipeline.BillResult` only to annotate three function signatures. So the separation the Stage 15 outcome describes held for direct imports (what its test checked) but not for transitive ones, before Stage 17 as well. Measured with a fresh interpreter: `answers` alone loaded none of them after fix (a); `exporter` still loaded all of them until fix (b).
- **Fix (a), `source/answers.py`.** `GeminiClient` and `Prompt` are imported under `TYPE_CHECKING` only. `load_freeform_prompt` and `answer_freeform` import `extractor` (the placeholder guard and the retry constants) and `gemini_client` (`load_prompt`, `TransientModelError`) inside the function. The prompt path uses `config.SOURCE_DIR`. The free-form interface, response contract and behaviour are unchanged.
- **Fix (b), `source/exporter.py`.** `from pipeline import BillResult` moved under `TYPE_CHECKING` (the module already has `from __future__ import annotations`; `BillResult` is used only in annotations). No behaviour change; `test_exporter.py` and `test_pipeline.py` pass.
- **Regression test, `tests/test_training_answers.py`.** `test_the_generator_loads_no_extraction_client_cache_or_sdk_at_import_or_run` starts a fresh interpreter (`-I`), imports `answers` and `training_answers`, runs `training_answers.main` to a temporary file, and checks `sys.modules` both after import and after the run for `google`, `google.genai`, `gemini_client`, `extractor`, `cache`, `pipeline`, `imaging`, `redaction`, `interaction_log` and `evaluate`. All absent. The direct-import test from Stage 15 stays.
- **Output unchanged.** The regenerated training answers are byte-identical to `source/eval/training_answers.csv` (SHA-256 `cce5009f…fc`), and no Q1 to Q12 code was changed.

### 2. Computed-fact wording (prompt)

- **Finding.** Rule 4 limited the "(computed by the model)" label to figures not in the data, but nothing said that the STANDARD ANSWERS and FACTS sections are calculated by code, so a model could read the label as applying to them, and rule 5 did not separate calculated facts from estimates.
- **Change, `source/prompts/freeform.md`.** Rule 2 now says STANDARD ANSWERS and FACTS were calculated by code from the bill, not by the model, are quoted as given and described as calculated from the bill, and are not recalculated. Rule 4 adds "Never put this label on a figure taken from BILL, STANDARD ANSWERS or FACTS." Rule 5 now says a calculated figure from the data is not an estimate, only a forecast or rough figure is labelled "Estimate:", and an answer already marked as an estimate stays one. Other rules unchanged.
- **Versioning (SPEC §9.5).** The text changed, so the changelog was updated. `freeform-v1` was never used for any request, so, following the precedent of the extraction drafts, the first text's row is kept as `freeform-v1-draft` (SUPERSEDED, never used, hash `838ea957…3502`) and a new `freeform-v1` row carries the final text's SHA-256 `71d76d7e7795db85ef7ac2694f9e416c55a05bb938255463ba4cacd211d1f20a`. The version label stays `freeform-v1` (SPEC stage 9b says "`freeform` prompt v1"); say if a bump to `freeform-v2` is preferred.
- **Tests.** `test_the_prompt_does_not_attribute_calculated_facts_to_the_model` checks the three new statements and that the label appears once, in the rule for the model's own figures.

### 3. Implementation decisions the SPEC does not define

Both are **implementation decisions**, not SPEC requirements. SPEC §9.3 lists "months above 100/200/300 units" with no window and states no question length.

- **Months-above window.** The months above 100, 200 and 300 units are taken from the preceding W12 window (the 12 months before the bill month, as for Q2 and Q6), strictly greater than the threshold. The current month is not included. Recorded in the `build_facts` docstring and here.
- **Question cap.** A free-form question is limited to `MAX_QUESTION_CHARS = 500` characters after trimming; an empty or longer question raises `FreeformError` before any request. Recorded in a comment on the constant and here.
- **Test.** `test_the_question_cap_and_w12_window_are_documented_implementation_decisions` keeps the cap value and the "Implementation decision" notes from being lost silently.

### Validation

Focused tests (`test_freeform.py`, `test_training_answers.py`, `test_prompts.py`, `test_extraction_prompt.py`, `test_exporter.py`, `test_pipeline.py`) pass; full suite 903 passed (900 before); `ruff check`, `ruff format --check` and strict `mypy .` clean; trajectory check run after the INDEX review state (still pending).

### Changed files in this follow-up

- Modified: `source/answers.py`, `source/exporter.py`, `source/prompts/freeform.md`, `source/prompts/CHANGELOG.md`, `source/tests/test_freeform.py`, `source/tests/test_training_answers.py`, and this folder's `prompt.md` and `outcome.md` (appended sections only).

## Addendum 2026-12-05: commit record

- **Committed in `19c1f77`** ("feat: add free-form answer backend and freeform-v1 prompt"): `source/answers.py`, `source/exporter.py`, `source/gemini_client.py`, `source/prompts/freeform.md`, `source/prompts/CHANGELOG.md`, `source/tests/test_extraction_prompt.py`, `source/tests/test_freeform.py`, `source/tests/test_training_answers.py`, this folder's `prompt.md` and `outcome.md`, and the two Stage 17 rows of `source/trajectory/INDEX.md`.
- **Review headers.** In this commit the "Review status:" line of this folder's `prompt.md` and `outcome.md` was changed from "not yet reviewed" to "reviewed by Ali on 2026-12-05", to match the INDEX. Nothing else in those files changed.
- **Verification.** The staged tree was exported and checked before the commit: 861 tests passed and 42 were skipped there (the skips need git-ignored local resources; the full working tree ran all 903), `ruff check`, `ruff format --check`, strict `mypy` and the trajectory check clean.
- The original text and the follow-up addendum above are unchanged. The INDEX `git_commit` column was set to this hash in the commit that records the references.
