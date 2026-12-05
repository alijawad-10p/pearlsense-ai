# Implementation report

Written 2026-12-06 at the end of stage 10e. Numbers come from this run (cache replay of the 10 test bills, the test suite and the packaging check). Where nothing was measured, it says "not measured".

## 1. Summary

PearlSense AI reads Pakistani electricity bills (K-Electric, LESCO, IESCO) with Gemini and answers 12 standard questions about each. One pipeline serves both the Streamlit app and the batch command: decode, mask personal details locally (mandatory, approved by a person), extract with Gemini under a strict schema, validate, run 18 arithmetic checks, normalize, project the 18-key Level 1 JSON, and answer Q1 to Q12 in plain Python from the validated bill. The model never does arithmetic and never writes the standard answers. The app has three pages (Decode a bill, Results, Batch) plus a privacy page, and the batch command writes `output/level1.csv` and `output/level2.csv` and verifies them against the organizer templates. The Q&A box answers free-form questions from validated values only, as text. `MODEL_NAME` is limited to four allowed Gemini models, with `gemini-3.5-flash` as the default and final model.

## 2. Submission readiness

| Item | Status | Detail |
|---|---|---|
| `output/level1.csv` and `output/level2.csv` present, headers exact | ✅ | `bill_id,json` and `bill_id,question_id,question,answer`; checked by `scripts/package_submission.py --check` |
| Row counts 10 and 120 | ✅ | the files in `output/` pass; they are an earlier run by a non-submitted model, see below |
| Output made by the final model with the final wording | ❌ | `output/` still holds the earlier run. The cache holds entries of the earlier, non-submitted model only, so a real run with `gemini-3.5-flash-lite` needs fresh requests (Ali's step). The cache replay path is gone: cache lookups use the active model name, and the earlier model cannot be selected. The cache replay of the new wording was written to a scratch folder, not to `output/` |
| Allowed model enforced | ✅ | allowlist in `config.py` (app, batch, Q&A and evaluation scripts); `.env.example` and the README name only allowed models |
| `source/.env` model | ✅ | `gemini-3.5-flash-lite`, the same as the default (not read in this stage; set by the earlier switch) |
| README sections (How to run, Model, AI usage, privacy, output verification) | ✅ | rewritten in stage 10e |
| No API key in packaged files | ✅ | key-pattern scan in the packaging script, covered by tests |
| No hard-coded test answers | ✅ | no test bill id and no Level 2 answer text appears in program code (scan in the packaging script) |
| Package script | ✅ (check-only) | `python scripts/package_submission.py --check` runs; it currently reports 32 problems, all of the form "not tracked by git, would be left out", because the new files are not committed yet (see `eval/commit-plan.md`). The zip has not been built |
| Demo | ❌ pending | `demo/` holds only `.gitkeep` |
| Manual UI checklist reviewed by the owner | ❌ pending | `eval/ui/README.md`, stage 10e section added |

## 3. Level 1

Non-null keys per bill and check results, from the cache replay of the test bills (the `output/level1.csv` bytes were reproduced exactly):

| Bill | Non-null keys | Checks (pass / flag / n/a) | Flagged |
|---|---|---|---|
| IESCO_0002 | 18/18 | 8 / 1 / 9 | C7 (12-month history) |
| IESCO_0003 | 18/18 | 9 / 0 / 9 | none |
| IESCO_0005 | 18/18 | 9 / 0 / 9 | none |
| KESC_0002 | 18/18 | 13 / 0 / 5 | none |
| KESC_0003 | 18/18 | 13 / 0 / 5 | none |
| KESC_0005 | 16/18 (`previous_reading`, `current_reading` null) | 12 / 0 / 6 | none |
| KESC_0006 | 18/18 | 13 / 0 / 5 | none |
| LESCO_0001 | 18/18 | 8 / 1 / 9 | C8 (fuel-adjustment reference units) |
| LESCO_0002 | 18/18 | 8 / 1 / 9 | C8 |
| LESCO_0008 | 17/18 (`arrears` null) | 9 / 0 / 9 | none |

A key counts as non-null when its value is not null; an empty list (for example `taxes`) counts.

Known extraction weaknesses:

- IESCO_0002: the August 2025 history row is printed over the table header and was skipped (11 of 12 months), so C7 flags it and the history answers use 11 months. The prompt is frozen and is not changed for a test bill (SPEC §18.3).
- LESCO_0001 and LESCO_0002: C8 flags the printed fuel-adjustment reference units.
- KESC_0005: the two meter readings were not read; LESCO_0008: `arrears` not read.
- C4 (charges add up to the total) is not applicable on IESCO_0002, IESCO_0003, IESCO_0005, LESCO_0001 and LESCO_0002 under the cached extractions: the charge lines do not carry a printed total to compare against. It is n/a, not a false positive. It passes on all KESC bills and LESCO_0008.
- Accuracy against the organizers' answers is not measured (no test-set ground truth). Training accuracy of the earlier model is in `eval/reports/`; accuracy of `gemini-3.5-flash-lite` is not measured. The earlier reports are static files (see `eval/reports/README.md`); they are not reproducible from the code.

## 4. Level 2

How each answer is computed (all deterministic, from the validated bill and the normalized months; no model call):

| Q | Computation |
|---|---|
| Q1 | net-metered or standard, from the evidence flags the model read plus the customer type |
| Q2 | highest units among the 12 months before the bill month; excluded months named; current month compared |
| Q3 | printed fuel-adjustment lines (FPA/FCA), deduplicated, zero lines dropped, with the reference month and where it was read from |
| Q4 | first line "By {due}: pay PKR {payable_within}, no surcharge", then each later tier with payable and surcharge (= payable minus payable_within; "printed figure differs" when the printed surcharge differs by 1 or more); tiers on or before the due date and tiers with conflicting dates are dropped |
| Q5 | current month units against the same month last year, difference and percent |
| Q6 | mean units of the 12 months before the bill month, difference from the current month in units and percent |
| Q7 | summer (June to August) and winter (December to February) totals and monthly averages inside the 12-month window, and their difference |
| Q8 | each month of the printed payment history classified (nothing due, paid in full, partly paid, unpaid, not shown, unknown) by comparing the printed payment with the printed bill |
| Q9 | the current month and the two before it: overall direction and each step ("mixed" when they differ) |
| Q10 | estimate of next month's units: the same month last year, with the 3-month average as a cross-check |
| Q11 | estimate of the usual bill: mean of the printed bill amounts in the window, with sample size and arrears limits |
| Q12 | both readings of "last month's bill": this bill's month and the previous month, with the difference and, when it is not 0, the printed components |

Decisions applied: D1 history window is the 12 months before the bill month, current month excluded; D2 Q7 reports season totals and monthly averages; D3 Q10 uses the same month last year with a 3-month-average cross-check; D4 Q11 averages the printed bills and discloses arrears and sample size; D5 Q12 answers both meanings, with no tariff calculation; D6 Q9 uses the current month and the two before it. Decimals always show two places (owner decision of 2026-12-06, SPEC §12.1); a printed value keeps its printed digits.

This stage's Level 2 diff (cache replay against the `output/level2.csv` in the repository; `level1.csv` is byte-identical): **55 of 120 answers changed**, none of them numerically:

| Question | Bills changed | Change |
|---|---|---|
| Q2 | 1 (IESCO_0002) | "so it is excluded" for the one excluded month |
| Q3 | 4 (IESCO_0005, LESCO_0001, LESCO_0002, LESCO_0008) | duplicate lines removed; the "reference units differ" sentence dropped when the reference units are 0 or null |
| Q4 | 10 | new first line "By {due}: pay PKR ..., no surcharge"; surcharge computed as payable minus payable_within (for example KESC_0002: PKR 318 where the printed figure was 317.96) |
| Q5, Q6, Q7, Q10 | 9, 10, 10, 10 | percentages and averages now show two decimals (9.7% became 9.66%, 172.9 became 172.92) |
| Q12 | 1 (LESCO_0008) | the components sentence is omitted when the difference is 0 |

Q1, Q8, Q9 and Q11 did not change. These files were generated in a scratch folder; `output/` was not overwritten.

## 5. Privacy

- **Masking.** Tesseract OCR runs locally and proposes regions by label and pattern rules (names, addresses, GPS, phones, national IDs, emails, labelled identifiers). Pillow paints them on a copy. The original is never modified, committed or sent.
- **Approval.** A person reviews the masked preview and approves it; the approval is bound to a hash of the exact region set, so any change withdraws it. Only an approved, hash-matching image can reach `gemini_client.py`; a missing or invalid entry blocks.
- **OCR decision (2026-12-06).** Detection is assistive only. Review and approval remain the control, and zero detections never skip review. The README says: detection can miss meter numbers or photos; review exists for that.
- **Logged locally** in `source/logs/` (git-ignored): `llm_calls.jsonl` (full prompts, responses, hashes, free-form questions), `errors.log` (stack traces), `runs/` (batch reports). The extraction cache is in `source/.cache/` (git-ignored). Sanitized trajectory exports exclude raw text and free-form content.
- **Never leaves the machine:** originals, previews, OCR text, the redaction registry, the API key, logs. **What is sent to Gemini:** the masked resized PNG and the prompt text for extraction; the question text and validated bill values (no image) for free-form questions.
- **Disclosure** (README, SPEC §3): Claude Web inspected some challenge images before the masking gate existed; the exact set is unknown. A limited, approved exception for three masked training previews is recorded in SPEC §3 item 13.

## 6. AI engineering

- **Model.** `gemini-3.5-flash-lite` final and default; allowed: `gemini-3.5-flash-lite`, `gemini-3.5-flash`, `gemini-3.1-flash`, `gemini-3.1-flash-lite`; anything else fails at start-up. The cached test-bill extractions and the earlier CSVs come from an earlier, non-submitted model. The active model is never silent: the status pill, a start-up line (app and CLI), `model_requested` on every log line and the batch summary all show it. The app, batch, Q&A and evaluation share `config.load_settings`. The model IDs in the allowlist were not checked against a live model list in this stage (not measured).
- **Prompts** (`prompts/`, versions and SHA-256 in `prompts/CHANGELOG.md`): `extraction-v1` (frozen, not tuned on any bill), `schema_repair-v1`, `freeform-v2` (this stage: plain 1 to 3 sentences, glossary with CR = credit, flag-aware; v1 stays in the changelog).
- **Schema validation and repair.** Strict Pydantic models (`schemas.py`) validate every response; a compact response schema is sent to Gemini. On a validation failure one repair call sends the error paths and types only; a second failure marks the bill failed.
- **Retries and call budget.** Temperature 0. Transient errors retry up to 3 attempts per request (2 s and 4 s fallback waits; a provider-requested delay is honoured); a daily-quota 429 is not retried. One extraction per bill, at most one repair, one more request for a provider re-extraction when the provider disagrees with the file name. Free-form: one request per question, not cached. A batch of 10 bills is 10 requests in the normal case. Daily limits are not measured here.
- **Cache.** Keyed by image hash, prompt version and hash, schema hash and model name; entries are re-validated on read. A changed model never reuses another model's answers.
- **Error handling.** Typed model errors (`errors.py`: daily quota, per-minute limit, key rejected, network, schema, empty answer, other) map to a title and one sentence in the UI; quota and key errors lock the buttons that would repeat the request. Details go to the local log, not the page.

## 7. UI

Streamlit 1.68 with the 10Pearls design handoff (Indigo). Pages: **Decode a bill** (upload, local detection, masked preview with region add and remove, approval, extract), **Results** (title "{Provider} bill · {Month Year}", four KPI cards, tabs Overview, Questions, Level 1 JSON, Checks, History; credits read "PKR {amount} credit" and a covering credit reads "Nothing to pay"; checks listed with plain names and the not-applicable ones in a collapsed expander; Q&A with the 12 standard questions as pills and a free-form box), **Batch** (fixed to the challenge test set, progress list, KPI cards, verification card with downloads), and a hidden **Privacy** page. `/ask` and `/bill-details` redirect to Results. Screenshots at 1440 px (Results with a credit bill, Checks, Batch) were taken from synthetic data only and checked in this stage.

## 8. Testing

- `pytest`: **1177 passed** (this run).
- `ruff check` and `ruff format --check`: clean. `mypy` strict: clean (the packaging script was also checked).
- Ground truth: `ground_truth.py --validate` reports 5 of 5 files valid, 0 problems.
- `export_trajectory.py check`: 0 errors, 15 warnings (rows not yet reviewed).
- Cache replay of the 10 test bills: 0 requests blocked or sent; `level1.csv` byte-identical.
- Open manual checks: the stage 10e section and the earlier sections of `eval/ui/README.md` (none reviewed by the owner yet); the batch progress list during a live run (styled by CSS tests only, not photographed); a real extraction and Q&A with `gemini-3.5-flash-lite` (not run).

## 9. Limitations and risks, ranked by score impact

1. **The final CSVs are not from the final model.** Until one real run with `gemini-3.5-flash-lite` writes `output/`, the files are the older run with the old Level 2 wording. Highest impact, one command, needs the daily quota.
2. **Extraction accuracy of `gemini-3.5-flash-lite` on the test bills is unknown** (not measured); a different model may read different values, and the checks and answers follow.
3. **Level 1 scoring rule is unknown** (per-field exact match is a working assumption, unconfirmed by the organizers); null fields and rounding choices matter.
4. **Known weak bills:** IESCO_0002 (11 of 12 history months), KESC_0005 (readings null), LESCO_0008 (`arrears` null), LESCO_0001 and LESCO_0002 (C8 flag).
5. **Free-tier limits.** A daily quota stops a run; the app locks and shows the reset time, but a partial run cannot be published.
6. **Detection misses.** OCR can miss meter numbers and photos; safety rests on the owner reviewing every preview.
7. **No demo yet**, and the UI checklists are unreviewed.
8. **Uncommitted work.** Most files are uncommitted; the packaging script refuses until they are committed.

## 10. Remaining steps before submission, in order

1. Review and commit following `eval/commit-plan.md` (add `/dist/` and `*.stale` to `.gitignore` first; remove the two `.stale` files).
2. Confirm `MODEL_NAME=gemini-3.5-flash-lite` in `source/.env` (or empty for the default).
3. Run the manual UI checks (`eval/ui/README.md`) on a bill you are willing to review, then mask and approve the 10 test bills.
4. Run the final batch with `gemini-3.5-flash-lite` (`python run_batch.py`) when the daily quota allows; check `output/` and the verification card; do not mix models.
5. Run `python scripts/package_submission.py --check`, then without `--check` to build `dist/submission.zip`.
6. Record the demo in `demo/` (optional).
7. Review the trajectory records (`python export_trajectory.py check --strict`) and submit before 6 December 2026, 11:59 PM PKR.
