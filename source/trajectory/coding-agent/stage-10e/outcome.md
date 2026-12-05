# Stage 10e outcome: consolidated fixes, submission guard, commit plan, report

Written by the coding agent, 2026-12-06. Not reviewed. Synthetic data and fake clients only; no `.env` was read, no
challenge image was inspected, nothing was staged, committed or pushed, and no model request was made (the Level 2
comparison replays the local cache through a client that cannot send).

## A. Submission

- `MODEL_NAME` allowlist in `config.py` (`gemini-3.5-flash` default, `gemini-3.5-flash-lite`, `gemini-3.1-flash`,
  `gemini-3.1-flash-lite`); any other value fails at start-up with a message naming the list. Covers the app, batch, Q&A
  and `evaluate.py` (its pin is now the default model). `.env.example` updated.
- README rewritten: final model, allowed list, How to run, Model, AI usage, privacy (three steps), output verification.
- `scripts/package_submission.py` (`--check` writes nothing; otherwise `dist/submission.zip`): output holds only the two
  CSVs; `source/` is git-tracked files only; `demo/` if present. Fails on wrong headers, ids, row counts, bad JSON or
  keys, API-key patterns, non-allowed model names, test bill ids or Level 2 answers in code, and on files under
  `source/` that are neither tracked nor ignored. Six tests.

## B. Level 2 (level1.csv byte-identical)

- Q4 first line "By {due}: pay PKR {payable_within}, no surcharge"; later tiers only; surcharge = payable minus
  payable_within; conflicting tiers dropped. Q3 deduplicated, zero lines dropped, the reference-units sentence dropped
  for 0 or null. Q12 components sentence omitted at a zero difference. "it is" for one excluded month. Decimals always
  2 places.
- C1 is n/a when payable_within is 0 or less or there is no after-due amount. C4 is n/a (not a false positive) on
  IESCO_0002, IESCO_0003, IESCO_0005, LESCO_0001 and LESCO_0002 under the cached extractions; it passes on the KESC
  bills and LESCO_0008.
- Cache replay against the repository `level2.csv`: 55 of 120 answers changed (Q2 1, Q3 4, Q4 10, Q5 9, Q6 10, Q7 10,
  Q10 10, Q12 1); `level1.csv` identical. Written to a scratch folder; `output/` was not touched.

## C. Results and D. Batch

- Title "{Provider} bill · {Month Year}"; no leading minus on the page (credits read "PKR {amount} credit", the Payable
  card reads "Nothing to pay" in success green); CSV and JSON stay signed. Units card: "Net metering · see History" or
  "Not printed". Checks: plain name and result per row, raw text in the tooltip, n/a rows in a collapsed expander.
- Q&A: `freeform-v2` prompt and changelog row (plain 1 to 3 sentences, glossary, flag-aware), amounts in the context
  pre-formatted, list markers and emphasis stripped, palette avatars, one muted "Text only" caption.
- Batch: folder boxes disabled with the fixed-to-the-test-set tooltip; progress list styled as one card with dividers;
  "Need review" counts bills with a flag or a mismatch ("{n} flagged · {m} mismatched").

## E to G. Validation, records, commit plan, report

- `pytest` 1177 passed; ruff, ruff format and mypy strict clean; `ground_truth.py --validate` 5 of 5 valid;
  `export_trajectory.py check` 0 errors.
- Screenshots at 1440 px (credit-bill Results, Checks tab, Batch) were taken from synthetic data in the scratchpad and
  looked at; the batch progress list during a live run was not photographed.
- SPEC change log row and edits (§5.4, §8.6, §8.7, §9.9, §12.1, §16.3), `eval/ui/README.md` page names and a 10e section.
- `eval/commit-plan.md` and `eval/implementation-report.md` written.

## Deviations to review

- Stages cannot be committed one by one for the shared UI files; `commit-plan.md` groups by area and explains why.
- `output/` still holds the earlier `gemini-3.8-flash` run; the final run with `gemini-3.5-flash` is Ali's step.
- `source/.env` still says `gemini-3.5-flash-lite` (temporary). The allowlist model IDs were not checked against a live
  model list.
