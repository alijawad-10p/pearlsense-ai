# Prompt: stage 10b, clear actionable error states (verbatim)

# Stage 10b: Clear, actionable error states

Save this prompt verbatim to `source/trajectory/coding-agent/stage-10b/prompt.md` and add its INDEX.md row (status: sanitized-pending-review) before starting.

## 1. Fix broken Material icons (root cause of "rror" and the earlier stray "i")
The global system-font rule overrides the Material Symbols font, so icon ligature names render as text.
- Exclude icon elements from the font rule: `[data-testid="stIconMaterial"]`, `.material-symbols-rounded` and any other Streamlit icon selector in the pinned version.
- Search the whole app for icon names rendering as text and fix every case.
- Add a test asserting the font rule does not target icon selectors.

## 2. One error, in the right place
- Show exactly one error callout. Remove the duplicate status line.
- Place it full width directly ABOVE the action bar, never inside it. The action bar layout stays as in 09f.
- Mark the stepper's Extract step as "Stopped" (danger state, x icon).
- Keep the masked preview, the regions and the approval when a call fails. The user retries without redoing review.

## 3. Error catalogue (map in one place, e.g. `errors.py`, and unit-test every mapping)
Each error has: a title, one plain sentence, "What to do", an optional action button, and a collapsed "Technical details" section holding the raw exception type and message (already sanitized: no key, no image data).

| Cause | Title | Sentence | What to do / action |
|---|---|---|---|
| 429, daily quota (RPD) | Today's free Gemini limit is used up | The free tier allows a fixed number of requests per day for this model. | "It resets at {reset_local} ({reset_relative}). Your masked bill and approval are saved." No retry button. Mention that another model can be set in `.env` (`GEMINI_MODEL`). |
| 429, per-minute (RPM/TPM) | Too many requests in a minute | Gemini asked us to slow down. | "Wait {retry_seconds}s, then try again." "Try again" button, disabled with a countdown until the retry delay passes. |
| 401/403 or invalid key | Gemini key not accepted | The API key in `.env` is missing, wrong or not enabled. | "Check `GEMINI_API_KEY` in `.env` and restart the app." |
| Network / timeout | Can't reach Gemini | The request didn't get through. | "Check your connection." "Try again" button. |
| 5xx / overloaded | Gemini is busy | The service had a temporary problem. | "Try again in a minute." "Try again" button. |
| Response blocked / empty | Gemini returned no answer | The model didn't return usable data for this bill. | "Try again, or try a clearer photo." |
| Schema invalid after repair | Couldn't read this bill reliably | The answer didn't pass validation, so nothing was saved. | "Try again or use a clearer image." |
| Anything else | Something went wrong | Nothing was saved. | "Try again." Raw details only in Technical details. |

Rules:
- Distinguish daily from per-minute 429 using the error's quota details (quota id / metric containing "PerDay" vs "PerMinute") and its `retryDelay`. If you can't tell, treat it as per-minute and say so in Technical details.
- `reset_local`: next midnight in `America/Los_Angeles`, converted to the user's local zone with `zoneinfo` (DST-aware), formatted like "1:00 PM today". Unit-test across a DST boundary.
- No automatic retries on a daily-quota 429, and failed attempts are logged to `llm_calls.jsonl` with the error class. The per-bill call budget stays as specified.
- Never show raw exception text outside "Technical details".
- Use the same catalogue on Bill details, Ask and Batch. Batch shows a per-row status plus one summary callout, e.g. "Stopped at 4 of 10: today's free limit is used up. Finished rows are saved; re-run after {reset_local} and they'll come from the cache."

## 4. Model setting
Confirm the model is read from `GEMINI_MODEL` (default unchanged), shown in the status pill ("Gemini {model} · free tier · masking on", truncated sensibly), and recorded in every log line and the cache key. Document in the README that final CSVs must come from one model, and which one. Don't read `.env`.

## Constraints
Same as previous stages:
- Preserve extraction, prompts, schemas, CSV contracts, the Decimal writer, redaction, explicit approval and privacy wording.
- No new dependencies.
- Use fake clients that raise each error type in tests.
- Don't read `.env`, inspect challenge images, make real model requests, stage, commit or push.

## Validation and report
Run full pytest (report the passed count), ruff check, ruff format --check, strict mypy, ground-truth validation and `export_trajectory.py check`. Take headless-Chrome screenshots of the daily-quota, per-minute and invalid-key states (fake client, synthetic bill) at 1440 and 390, and look at them before reporting.

Report: fixed items, the error mapping table as implemented, screenshot paths, changed files, actual validation results, and manual checks for me.

---

Note: the pasted message also carried a screenshot of the broken "rror" icon text beside the duplicated error callout; it is not stored.
