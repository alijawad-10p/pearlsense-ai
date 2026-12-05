# Outcome: stage 07, production extraction pipeline and Retry-After handling (agent-written summary)

- Tool: Claude Code (VS Code extension)
- Source: written by the coding agent after the work; it is a summary, not a verbatim record. The instructions are in `prompt.md`.
- Review status: not yet reviewed
- Stage numbering: "Stage 07" follows the user's labels. **No Gemini request was made**, no challenge image or preview was opened, `.env` was not read, the `extraction-v1` prompt and the compact provider schema were not changed, and `source/data/redaction.json` was not modified. All tests use synthetic images and scripted fake provider responses.

## Work done

1. **`extractor.py`.** `Extractor.extract` accepts only an approved `RedactedImage`. It looks up the cache (a hit is re-validated and logged as a `cache_hit` record, with no request), makes one request, retries transient errors up to two more times, validates strictly, and makes at most one schema-repair request. The repair request carries the extraction prompt, the previous response and a list of field paths and error types only. A second invalid response raises `ExtractionError`. Validated text is cached; invalid text never is. Every attempt keeps its link to the previous one through `parent_record_id`.
2. **`pipeline.py`.** `process_bill` decodes, passes the redaction gate, extracts, applies the provider rule (one fresh extraction that bypasses the cache on a mismatch, then `provider_mismatch` with the expected provider in Level 1), normalizes, runs the checks and projects Level 1 from the validated bill. `process_folder` runs bills in turn, turns per-bill image, redaction, model and extraction errors into failed results (18 null Level 1 keys, provider from the file name) and raises `TemplateError` for a missing folder or image. `BillResult` hides extracted values from `repr`.
3. **Supporting changes.** `GeminiClient.request_key`, `record_id` on failed attempts, a small file store in `cache.py`, `checks.expected_provider`, and `poc.py` reusing the extractor's `validation_errors`.
4. **`schema_repair-v1`.** `prompts/schema_repair.md` was a placeholder; the first real version was written from SPEC §9.4 only and added to `prompts/CHANGELOG.md`. It was not tuned on any bill or response. The existing placeholder test now covers only the free-form prompt.
5. **Retry-After (follow-up).** `gemini_client.retry_delay` reads the `Retry-After` response header (seconds or an HTTP date, header names compared case-insensitively), then the `RetryInfo.retryDelay` entry of the error body. `TransientModelError.retry_after` carries it. The extractor waits the requested delay; without one it falls back to the 2 s and 4 s exponential backoff. Attempts stay bounded at 3 per request. A first version capped provider delays at 60 s; the user rejected that cap as arbitrary, and it was removed: a usable provider delay is honoured as given, and the backoff applies only when no usable delay is supplied. A 429 whose structured `QuotaFailure` details name a per-day quota (`gemini_client.is_daily_quota_exhausted`) is not retried: it raises `ModelError` at once without sleeping, resolving the earlier conflict with the SPEC §9.6 daily-quota rule. A 429 without such details, or naming a per-minute quota, is retried with its delay.
6. **Docs.** SPEC §9.6 retry row updated, and two change-log rows (the pipeline, then Retry-After).

## Tests and checks

- New tests: `tests/test_extractor.py` (cache, retries, backoff, header and body delays, an uncapped one-hour delay, daily-quota detection (fails at once, no sleep) versus a per-minute 429 (retried with its delay), a per-attempt fallback when a delay is unusable, attempts bounded at 3, repair, gate type check), `tests/test_pipeline.py` (provider rule, mismatch re-extraction, gate before any request, failed bills, folder run, pacing, `repr`), additions to `test_cache.py` and `test_gemini_client.py` (delay parsing: seconds, fractions, negative, non-finite, HTTP date, body fallback; `request_key`; `record_id`), and `tests/support.py` for the fake SDK and synthetic approved images.
- Results: pytest 700 passed (646 before the pipeline); Ruff check and format clean; mypy strict clean on 38 source files; strict trajectory check and `git diff --check` as reported in the session.

## Limits

- The pipeline has not been run against the real model on any bill.
- Not built: `run_batch.py`, CSV export and verification, exit codes and run reports, Q1 to Q12 answers (`BillResult` has no `answers` field yet) and the free-form prompt.
- Cache entries hold raw response text, which includes extracted values; they live in the git-ignored `.cache/` as SPEC §9.7 specifies.
- The delay-reading and daily-quota detection have only been tested against synthetic errors shaped like the SDK's; they have not seen a real 429 response. Daily quota is recognised only from structured `QuotaFailure` details; a real response shaped differently would be retried with its delay instead.
