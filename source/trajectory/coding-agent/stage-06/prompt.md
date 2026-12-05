# Coding-agent prompt: stage 06, first Gemini proof-of-concept runs on KESC_0004

- Tool: Claude Code (VS Code extension)
- Source: user messages in the current Claude Code session, copied from the session transcript
- Received: 2026-12-05
- Stage numbering: "Stage 06" is the user's label for the proof-of-concept runs that follow the frozen prompt (Stage 05). Only the masked, approved `KESC_0004` was sent to Gemini. No AI agent viewed any challenge image or preview; the bill facts about `KESC_0004` in the follow-ups are user-provided evidence.
- Review status: not yet reviewed
- Each prompt is between its `~~~~` fences, unmodified, in the order received. The first is the initial prompt, the rest are follow-up instructions.

## Initial prompt, received 2026-12-05

~~~~text
Continue from commit `e4511b3`.

### 1. Create the prompt tag
- Verify `e4511b3` contains the frozen `extraction-v1` prompt.
- Check that `prompt-v1` does not already exist.
- Create an annotated tag `prompt-v1` on `e4511b3`.
- Do not push.

### 2. Verify KESC_0004 locally
- Trace the existing image-loading, redaction and Gemini client interfaces.
- Run the actual redaction gate for `KESC_0004` using its approved registry entry.
- Verify the returned object is a `RedactedImage`.
- Report only success/failure, image dimensions, masked-region count and relevant hashes.
- Never display, inspect or print image pixels, OCR text or PII.
- Do not access the other four bills.

### 3. Prepare the first request
- Inspect whether the existing code can send the approved `RedactedImage` using `extraction-v1`.
- If a small runner is needed, implement the simplest possible one using existing components.
- Do not add dependencies or redesign anything.
- Do not make a Gemini generation request yet.

### Restrictions
- Do not read or print `.env` or the API key.
- Do not change `data/redaction.json` or its approval.
- Do not inspect any challenge image or preview.
- Do not stage, commit or push.

Report the tag, gate result, runner status and any blockers. Stop before the API request.
~~~~

## Follow-up instruction 1, received 2026-12-05

~~~~text
Proceed with the first Gemini POC request.

From `source/`, run `python poc.py --send`.

Strict boundaries:
- Send only `KESC_0004` through the existing approved redaction pipeline.
- Use the frozen `extraction-v1` prompt and current schema unchanged.
- Use the configured `gemini-3.8-flash` model.
- Make one generation attempt. Do not retry, repair, tune the prompt or switch models.
- If the request fails, stop and report the sanitized error. Do not make another request.
- Do not read or print `.env`, API keys, OCR text, image pixels or extracted field values.
- Do not access any other challenge bills.
- Do not stage, commit, tag or push anything.

Afterward, report:
1. Request success or failure.
2. Model and prompt hash.
3. Response schema validation result.
4. Extracted field counts and null counts only.
5. Token usage and request metadata, if returned.
6. Whether an interaction log was created.

Keep raw response data local. Do not expose PII in your report.
~~~~

## Follow-up instruction 2, received 2026-12-05

~~~~text
Make the second Gemini POC attempt from `source/` using `python poc.py --send`.

Use exactly the same configuration as the first attempt:
- Model: `gemini-3.8-flash`
- Prompt: frozen `extraction-v1`
- Same schema
- Same approved, masked `KESC_0004` image

One request only. No retries, prompt changes, schema changes, model switches or fallback.

Do not read or print `.env`, API keys, OCR text, image pixels or extracted field values. Do not access other bills.

Afterward, report success/failure, schema validation, field/null counts, token usage if returned, and interaction-log status. Keep raw response data local.

Do not stage, commit, tag or push anything.
~~~~

## Follow-up instruction 3, received 2026-12-05

~~~~text
Implement SPEC §9.10 fallback 1 for Gemini schema compatibility.

- Simplify only `schemas.gemini_response_schema()` and its provider-facing tests.
- Preserve the internal Pydantic models, extraction contract, Level 1 projection, Level 2 logic and frozen `extraction-v1` prompt unchanged.
- Remove verbose/repeated descriptions from the Gemini schema.
- Remove unnecessary array `maxItems` constraints.
- Preserve required fields, types, nullability and object structure wherever Gemini supports them.
- Keep strict local Pydantic validation authoritative. Do not weaken local validation.
- Add tests proving the simplified provider schema still represents the required extraction fields and accepts a valid fixture locally.
- Generate and report the new schema SHA-256 and schema size.
- Run the full test, lint, format, type-check and strict trajectory checks.

Do not make any Gemini API request. Do not change the approved redaction registry or inspect any bill images, previews or OCR text. Do not read `.env` or expose secrets. Do not stage, commit, tag or push.

Report the exact changes, checks and any remaining schema limitations. Stop after the local dry run.
~~~~

## Follow-up instruction 4, received 2026-12-05

~~~~text
Make one Gemini POC request from `source/` using `python poc.py --send`.

Use:
- Model: `gemini-3.8-flash`
- Frozen prompt: `extraction-v1` (unchanged)
- Compact schema SHA-256: `a07e3449713f4f89f274cb49d62d75409aff1162c1f9c2d1dcd7dd1b5c768edb`
- Same approved, masked image: `KESC_0004`

One request only. No retries, repairs, prompt/schema changes, model switches or fallback.

Do not read or print `.env`, API keys, OCR text, image pixels or extracted values. Do not access other bills.

Report success/failure, schema validation, field/null counts, token usage if returned, and interaction-log status. Keep raw response local.

Do not stage, commit, tag or push anything.
~~~~

## Follow-up instruction 5, received 2026-12-05

~~~~text
Investigate the first successful Gemini response. Do not make another API request.

1. Diagnose `taxes.1.label` without printing or exposing its value. Report only its length and the Unicode categories of characters that violate the current pattern.
2. Compare the returned net-metering evidence codes against the documented KESC_0004 classification in SPEC. Report the conflict without exposing extracted values.
3. Check whether the tax-label validation pattern is unnecessarily ASCII-restricted. Recommend the narrowest safe Unicode-compatible adjustment, preserving the 60-character limit and rejecting control characters.
4. Do not change the extraction prompt or weaken unrelated validation.
5. Do not inspect images, previews or OCR text. Do not read `.env` or expose secrets.
6. Do not make API requests, repair responses, stage, commit, tag or push.

Report findings and the smallest proposed code change. Stop for review.
~~~~

## Follow-up instruction 6, received 2026-12-05

~~~~text
Apply the narrow tax-label validation fix.

- Update the label pattern to `^[A-Za-z0-9\p{P} +]{1,60}$`.
- Add focused accepted/rejected tests, including the punctuation categories identified in the investigation, control characters, `<`, `>`, empty strings and 61-character labels.
- Update SPEC §7.1 and its change log.
- Keep the extraction prompt, Gemini schema, other validators and extraction logic unchanged.
- Run the full test, lint, format, type-check and strict trajectory checks.

Do not make API requests or inspect images, previews or OCR text. Do not read `.env`. Do not modify the redaction registry. Do not stage, commit, tag or push.

Report the diff and checks, then stop.
~~~~

## Follow-up instruction 7, received 2026-12-05

~~~~text
Correct the KE bill identity documentation based on the user's local review.

- Treat `KESC_0004` as the net-metering bill whose masked preview was locally reviewed and whose supplied transcription matches the successful Gemini response.
- Treat the previous SPEC classification of `KESC_0004` as standard and `KESC_0008` as net-metering as unreliable.
- Find all affected KESC_0004/KESC_0008 descriptions, expected anchors, layout notes and evaluation references in SPEC and related documentation.
- Correct only claims supported by existing documented anchors and the user's supplied KESC_0004 transcription. Do not invent replacement KESC_0008 values.
- Preserve original filenames and bill IDs. Do not rename or modify images.
- Record the discovery as a user-reviewed correction. Do not claim an AI agent inspected the image.
- Keep the extraction prompt and schemas unchanged.
- Do not inspect images, previews or OCR text. Do not read `.env`.
- Do not make API requests, modify the redaction registry, stage, commit, tag or push.
- Run full tests, lint, format, type-check, strict trajectory validation and `git diff --check`.

Report every documentation correction and any remaining uncertainty. Stop for review.
~~~~

## Follow-up instruction 8, received 2026-12-05

~~~~text
The full KESC bill transcription WAS supplied earlier in the conversation, followed by confirmation that it came from the masked KESC_0004 preview. The transcription heading said KESC_0008, but the user clarified its source was the masked image.

Update SPEC.md and source/eval/poc.md to reflect the supplied transcription as user-provided evidence for KESC_0004. Include its confirmed bill month (Jun-26), customer type NM, net-metering benefit (-114,640.13), current-month charges (45,570.25), and other relevant extraction anchors.

Do not claim these values were independently verified by an AI agent. Preserve the original filenames and bill IDs. Do not invent KESC_0008 values or change prompts, schemas or extraction code.

Run all checks. Do not inspect images, read .env, make API requests, modify the redaction registry, stage, commit, tag or push.

Report the corrections and stop.
~~~~

## Follow-up instruction 9, received 2026-12-05

~~~~text
Make one Gemini POC request from `source/` using `python poc.py --send`.

Use exactly:
- Model: `gemini-3.8-flash`
- Prompt: frozen `extraction-v1` (unchanged)
- Compact schema SHA-256: `a07e3449713f4f89f274cb49d62d75409aff1162c1f9c2d1dcd7dd1b5c768edb`
- Same approved, masked image: `KESC_0004`
- Updated local tax-label validator

One request only. No retries, repairs, prompt/schema changes, model switches or fallback.

Do not read or print `.env`, API keys, OCR text, image pixels or extracted values. Do not access other bills.

Report request result, strict validation, field/null counts, token usage if returned, and interaction-log status. Keep raw response local.

Do not stage, commit, tag or push anything.
~~~~

## Follow-up instruction 10, received 2026-12-05

~~~~text
Record the successful `KESC_0004` POC run in `source/eval/poc.md` and the Stage 06 trajectory.

Include the request configuration, latency, token counts, strict-validation result, field/null counts, and the change in net-metering evidence codes. Record the four-value agreement as consistency with user-provided evidence, not ground-truth verification.

Preserve the prompt and schema hashes. Keep raw response values and image data out of documentation. Do not inspect images, read `.env`, or make another API request.

Run pytest, Ruff check/format, mypy, strict trajectory validation, and `git diff --check`. Report changed files and results.

Do not stage, commit, tag or push.
~~~~
