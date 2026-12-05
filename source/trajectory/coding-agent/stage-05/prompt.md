# Coding-agent prompt: stage 05, first Gemini proof-of-concept preparation (frozen extraction prompt)

- Tool: Claude Code (VS Code extension)
- Source: user message in the current Claude Code session, copied from the session context
- Received: 2026-12-05
- Stage numbering: "Stage 05" follows the user's stage labels (Stage 04 was the Gemini integration foundation). The work prepares SPEC §20 stage 1b and freezes `extraction-v1`; no request was made. The Stage 00 to 04 records are unchanged.
- Review status: not yet reviewed
- The prompt text is between the `~~~~` fences below, unmodified.

~~~~text
Prepare the first Gemini proof of concept. Continue from the current committed state.

**Model:** `gemini-3.8-flash`

1. Set only `MODEL_NAME=gemini-3.8-flash` in `source/.env`. Preserve all other variables. Never print or expose `.env` contents or the API key.
2. Review `SPEC.md`, `schemas.py`, `gemini_client.py` and the existing prompt conventions.
3. Create and freeze the first extraction prompt for the internal `ExtractedBill` schema. It must:
   - Extract only information printed on the bill.
   - Preserve printed values and signs exactly.
   - Use null for missing or unreadable fields.
   - Never infer, calculate, correct or invent bill values.
   - Distinguish uncertain readings from confident extraction.
   - Return only schema-conforming structured data.
4. Record the prompt version and rationale in the existing prompt/evaluation documentation. Add the exact coding-agent prompt and outcome to the Stage 05 trajectory.
5. Add or update focused tests for the prompt and schema integration.

**Do not:**
- Make any Gemini API generation request yet.
- Open, inspect or analyze challenge images or previews.
- Change the redaction registry or approval.
- Tune the prompt against test-set results.
- Add dependencies or redesign the architecture.
- Stage, commit or push.

Run all five project checks and `git diff --check`. Report the exact prompt, model configuration status (without exposing `.env`), changed files and test results. Stop for my review before the first API request.
~~~~

## Follow-up instruction, received 2026-12-05 (before the first Gemini request)

~~~~text
Make one targeted correction before the first Gemini request.

1. Align Core Rule 5 in `source/prompts/extraction.md` with SPEC decision A7:
   - Preserve handwritten numeric values when they clearly represent bill-relevant information.
   - Ignore identifying handwriting and non-bill annotations.
   - Continue ignoring PAID/bank stamps, circles, ticks and watermarks unless explicitly relevant to a printed bill value.
2. Preserve the rest of the prompt unchanged.
3. Record the correction and updated SHA-256 in `prompts/CHANGELOG.md`. Keep the previous hash as a superseded, unused pre-request draft.
4. Update the prompt hash test and relevant documentation.
5. Correct stale statements about the redaction registry being empty, without changing `data/redaction.json`.
6. Update Stage 05 trajectory records and INDEX accordingly.

Do not inspect images or previews. Do not read `.env`. Do not make any Gemini request. Do not change the schema, stage, commit or push.

Run all five project checks and `git diff --check`. Show me the revised prompt and exact diff for review.
~~~~

## Second follow-up instruction, received 2026-12-05 (before the first Gemini request)

~~~~text
Finalize the Stage 05 prompt correction.

1. Make one wording adjustment in Core Rule 5:
   - Preserve clearly readable, bill-relevant handwritten numeric values.
   - If handwriting obscures a printed value, use null and `handwriting_present`.
   - If a stamp obscures a printed value, use null and `stamp_overlaps_values`.
   - Keep the circle/tick clarification.
   - Continue ignoring PAID/bank stamps, photo overlays and watermarks as sources of bill values.
2. Update the prompt SHA-256, changelog, hash tests and documentation consistently. Keep the superseded draft hash.
3. Ensure Stage 05 trajectory records accurately preserve the original prompt and this follow-up. Do not rewrite earlier records.
4. Mark `ca-05-p` and `ca-05-o` reviewed in `source/trajectory/INDEX.md` as `reviewed | Ali | 2026-12-05`. Leave record header lines unchanged.
5. Run all five project checks and `git diff --check`.
6. Review the final diff. Keep `data/redaction.json` out of the prompt changes.

Do not inspect images or previews, read `.env`, make any Gemini request, stage, commit or push.

Report changed files, the final Rule 5, prompt hash and check results.
~~~~
