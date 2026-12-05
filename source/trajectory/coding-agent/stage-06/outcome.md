# Outcome: stage 06, first Gemini proof-of-concept runs on KESC_0004 (agent-written summary)

- Tool: Claude Code (VS Code extension)
- Source: written by the coding agent after the work; it is a summary, not a verbatim record. The instructions are in `prompt.md`.
- Review status: not yet reviewed
- Stage numbering: "Stage 06" follows the user's labels. Only the approved, masked `KESC_0004` was sent. No AI agent opened or described any challenge image or preview. Bill facts about `KESC_0004` are user-provided evidence, not agent verification.

## Work done

1. **Earlier-stage context, not Stage 06 work.** The annotated tag `prompt-v1` (on the Stage 05 commit `e4511b3`) and the redaction-gate trace for `KESC_0004` (approved entry; one mask; only success, dimensions, mask count and hashes reported) were done at the start of this session as preparation for the runs below.
2. **Runner.** `poc.py` sends one request for `KESC_0004` only. A dry run never reads `.env`. With `--send` it makes one attempt (no retries or repair), validates strictly with `ExtractedBill.model_validate_json`, and logs a `validation_failed` record with error path and type only. Tests in `tests/test_poc.py`.
3. **Four requests** (`gemini-3.8-flash`, `extraction-v1`, temperature 0):
   - 1: verbose schema, HTTP 503 (transient), about 5.9 s.
   - 2: same, HTTP 400, schema "too many states for serving", about 4.0 s.
   - 3: compact schema (SPEC §9.10 fallback 1) accepted, about 109.5 s, 3,526 / 1,567 / 6,931 tokens; strict validation failed on one tax label.
   - 4: after the label fix, `STOP`, 61,980 ms, 3,526 / 1,548 / 7,101 tokens, strict validation passed.
4. **Fallback 1.** Only `gemini_response_schema()` and its provider-facing tests changed: no descriptions, titles or array limits; required keys, nullable type arrays, string amounts, enums and `format: date` kept. Schema hash `a07e3449713f4f89f274cb49d62d75409aff1162c1f9c2d1dcd7dd1b5c768edb`.
5. **Label fix.** `Label` pattern widened to `^[A-Za-z0-9\p{P} +]{1,60}$` (SPEC §7.1), with tests. The prompt and the provider-facing schema were not changed.
6. **Identity correction.** From the user's local review, SPEC §4.1, §4.2, H6, §18.3 and `eval/poc.md` now record `KESC_0004` as a net-metering bill, using user-provided reference values (bill month, customer type, the net-metering benefit and the current-month charges). These come from the user's own transcription, not from model output and not from any AI agent's inspection. The earlier description of it as a standard bill is marked unreliable, and `KESC_0008` expectations are not invented.
7. **Recording the successful run.** `eval/poc.md` now holds request 4: configuration, latency, tokens, strict-validation result, field and null counts (211 leaves, 148 non-null, 63 null; 12 of 19 `printed_totals` null) and the change in net-metering evidence codes (four codes, then three: `net_metering_label` dropped). The prompt hash `8fcefb3e…` and schema hash `a07e3449…` are preserved. Raw response values and image data are not copied anywhere.

## Result and limits

- The proof-of-concept exit criterion (a strictly valid response on the training bill) is met.
- The four user-provided reference values appear in the response. This is consistency with user-provided evidence, not ground-truth verification of the extraction.
- Output is not fully repeatable at temperature 0 (evidence codes and some null counts differed between requests 3 and 4).
- Free-tier limits remain unverified (Ali fills them from AI Studio). `KESC_0008` expectations and the organizer question O1 remain open.
- Not built yet: the extractor module, schema repair, batch run and free-form fallback. Work is uncommitted.
