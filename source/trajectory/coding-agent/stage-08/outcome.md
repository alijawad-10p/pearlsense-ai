# Outcome: stage 08, batch runner and CSV exports (agent-written summary)

- Tool: Claude Code (VS Code extension)
- Source: written by the coding agent after the work; it is a summary, not a verbatim record. The instructions are in `prompt.md`.
- Review status: not yet reviewed
- Stage numbering: "Stage 08" follows the user's labels. **No Gemini request was made**, no challenge image or preview was opened, `.env` was not read, the `extraction-v1` prompt and the compact provider schema were not changed, and `source/data/redaction.json` was not modified. All tests use synthetic bills and scripted fake provider responses. The batch has not been run on real bills.

## Work done

1. **`calculations.py`.** Pure numeric helpers over the validated bill and its normalized view: month and window lookups, the 12-month window units, mean, percentage (only for a baseline above 0), highest month with ties, season months, payment classification (SPEC §12.2 Q8 order, PKR 1 tolerance) and printed bill amounts. A missing value stays `None`.
2. **`answers.py`.** Deterministic Q1 to Q12 answers in plain English from the validated bill, with no model call. Each answer names the months and values it used and says "The bill doesn't show ..., so ..." when data is missing. Q10 to Q12 start with "Estimate:" and state their method. The unreadable-bill answer is used for all 12 questions of a failed bill (SPEC §13.4). Question wording is never in code; it comes from the template CSV.
3. **`exporter.py`.** Reads both templates (header and row order kept, `TemplateError` for a missing file, wrong header or unknown `question_id`), writes `level1.csv` (`bill_id,json`, JSON from the exact writer) and `level2.csv` (`bill_id,question_id,question,answer`) in template order with `csv.writer` defaults and UTF-8, and re-reads them to verify: headers, row counts, `bill_id`, `question_id` and `question` identical to the template, no empty cell, every JSON cell exactly the 18 Level 1 keys in order, correctly typed and in canonical form, and Q1 to Q12 once per bill. Problems are reported without quoting any cell.
4. **`run_batch.py`.** Reads the templates, builds the extractor, runs `pipeline.process_folder` (redaction gate included) for the template's bills, writes and verifies the CSVs and writes a local run report under `logs/runs/<run_id>/report.json` (per-bill status, provider status, flagged check IDs, cache, repair and re-extraction flags, request IDs, model, prompt versions and hashes, schema hash, Git commit). Options: `--bills`, `--templates`, `--out`, `--no-cache`, `--stage`, `--pace`. Exit codes: 0 all bills succeeded with no review items, 1 a bill or the verification failed or the run could not start (no output is written in that case), 2 completed with a persistent `provider_mismatch`. The console shows one line per bill and a summary, with statuses and counts only.
5. **`pipeline.py`.** `BillResult` gained `answers`: the 12 answers for a read bill, the unreadable answers for a failed one.
6. **Failed bills.** A failed bill still gets rows: Level 1 with all 18 keys (null, `[]` for the two lists, provider from the file-name prefix) and unreadable answers. It never stops the others. A template bill with no result is written the same way.
7. **Docs.** SPEC §14 command line (`--pace`) and a change-log row.

## Tests and checks

- New tests: `tests/test_answers.py` (41: every question on synthetic bills, including ties, null months, partial seasons, zero and negative baselines, printed zero versus blank, unreadable and partial payments, the KE three-row table, an installment with adjustments, determinism, no model import), `tests/test_exporter.py` (16: template errors, order, quoting, UTF-8, CRLF, exact digits and nulls, failed and missing bills, and each verification failure), `tests/test_run_batch.py` (10: clean run, failed bill, model error, provider mismatch, verification failure, cache flags, stage flag, runs that cannot start, exit-code rules, defaults) and a `BillResult.answers` test in `tests/test_pipeline.py`.
- Results at the end of Stage 08 (historical, stage-specific): pytest 771 passed (700 before). Stage 09 later fixed eight audit defects in this code and brought the suite to 802 passed; see `stage-09/outcome.md`.
- Other results at the end of Stage 08: Ruff check and format clean; mypy strict clean on 45 source files; strict trajectory check and `git diff --check` as reported in the session.

## Limits

- Not run on real bills or the real model; the `output/` folder holds no generated files.
- The Level 2 wording is written from SPEC §12 and has not been compared with the organizers' reference style on any real bill. Answers are only as good as the extraction they read.
- Q3 lists fuel-adjustment figures from the charge lines typed `fpa`, the printed total and tax lines whose label mentions FPA or FCA; a layout that labels them differently would be reported as not shown.
- Q8 for KE judges the months its payment table prints (found through the joined payment rows).
- Pacing between bills is fixed by `--pace`; the free-tier request limits are still unverified, so no default pacing is applied.
- Not built: the Streamlit UI, `evaluate.py`, the free-form prompt and answer, the README run instructions.
