# Coding-agent prompt: stage 07, production extraction pipeline and Retry-After handling

- Tool: Claude Code (VS Code extension)
- Source: user messages in the current Claude Code session, copied from the session transcript
- Received: 2026-12-05
- Stage numbering: "Stage 07" follows the user's stage labels (Stage 06 was the proof-of-concept runs). The work implements the production extraction pipeline (SPEC §5.1, §9.6, §9.7, §13) then Retry-After handling, the removal of its first 60-second cap, and daily-quota detection. No Gemini request was made, no image or preview was opened, and the redaction registry was not touched.
- Review status: not yet reviewed
- Each prompt is between its `~~~~` fences, unmodified, in the order received. The first is the initial prompt, the rest are follow-up instructions.

## Initial prompt, received 2026-12-05

~~~~text
Continue from commit `5c4b7d8`.

Implement the production extraction pipeline using the existing architecture and decisions in `SPEC.md`.

- Add shared `process_bill()` and `process_folder()` flows for batch and UI use.
- Enforce the redaction gate. Only approved `RedactedImage` inputs may reach Gemini.
- Reuse frozen `extraction-v1`, the compact provider schema and existing Pydantic validation.
- Implement bounded transient retries and one schema-repair attempt as specified.
- Normalize and validate before returning results.
- Keep Level 1 as a projection of the validated internal extraction model.
- Keep logs free of image bytes, OCR text, PII and extracted values.

Keep the implementation simple. No new frameworks, services or unnecessary abstractions.

Use synthetic fixtures and mocked provider responses. Do not inspect challenge images, send Gemini requests, tune the prompt or change its hash.

Run relevant tests, Ruff, formatting and mypy. Report implementation, test results and blockers only.

Do not modify `source/data/redaction.json`. Do not stage, commit, tag or push.
~~~~

## Follow-up instruction 1, received 2026-12-05

~~~~text
The production pipeline is implemented. Make one focused follow-up:

1. Implement `Retry-After` handling for transient Gemini failures, honoring the provider's requested delay when available and retaining bounded exponential backoff as fallback.
2. Add focused tests for both header-based delays and fallback behavior. Keep retry limits bounded.
3. Update the relevant SPEC changelog.
4. Add the Stage 07 trajectory using the existing conventions. Preserve this prompt verbatim and summarize the implementation and test results in the outcome.
5. Run pytest, Ruff check/format, mypy, strict trajectory validation and `git diff --check`.

No Gemini requests, challenge-image access, `.env` access, prompt tuning or schema changes. Do not modify `source/data/redaction.json`.

Report changed files and check results. Do not stage, commit, tag or push.
~~~~

## Follow-up instruction 2, received 2026-12-05

~~~~text
Review Stage 07 and make one correction.

1. Remove the arbitrary 60-second cap on valid provider-supplied `Retry-After` delays. Honour the actual delay returned by the provider. Keep the maximum at 3 attempts and retain 2s/4s exponential backoff only when no usable delay is supplied.
2. Update the relevant tests and trajectory outcome to reflect this behaviour.
3. Audit Stage 07 prompt blocks against the session transcript for verbatim wording and correct order.
4. Check the outcome against the actual implementation and test results.
5. Check for secrets, PII, extracted values, image content or raw model responses.
6. Do not mark the trajectory reviewed. Report any issues and wait for my review.

Run pytest, Ruff check/format, mypy, strict trajectory validation and `git diff --check`.

No Gemini requests, image access, `.env` access, prompt tuning or schema changes. Do not modify `source/data/redaction.json`. Do not stage, commit, tag or push.
~~~~

## Follow-up instruction 3, received 2026-12-05

~~~~text
Resolve the remaining SPEC §9.6 inconsistency.

- Honour valid provider-supplied retry delays for normal transient errors, without an arbitrary time cap.
- Detect an explicit daily-quota exhaustion response and raise `ModelError` immediately instead of sleeping.
- Keep the 3-attempt limit and 2s/4s fallback when no usable delay is supplied.
- Add focused synthetic tests for daily-quota detection and normal long-delay handling.
- Update SPEC and Stage 07 outcome to match the final behaviour.

Do not change prompts or schemas. Do not make Gemini requests, inspect images, read `.env` or modify `redaction.json`.

Run pytest, Ruff check/format, mypy, strict trajectory validation and `git diff --check`.

Leave Stage 07 pending review. Report changed files and results. Do not stage, commit, tag or push.
~~~~
