# Outcome: stage 04, Gemini preparation (agent-written summary)

- Tool: Claude Code (VS Code extension)
- Source: written by the coding agent after the work; it is a summary, not a verbatim record. The instructions are in `prompt.md`.
- Review status: not yet reviewed
- Stage numbering: "Stage 04" follows the user's labels. The work prepares SPEC §20 stage 1b. **No bill image was sent to Gemini**, and no generation request was made.

## Work done

1. **`schemas.gemini_response_schema()`** (about 11 KB). Derived from `ExtractedBill`: nested models inlined, every key required, nullable values as type arrays, amounts as strings, patterns dropped and restated in descriptions. Only the SPEC §7.2 keywords are used (`GEMINI_SCHEMA_KEYWORDS`, asserted by a test). A valid sample bill conforms to it under `jsonschema`.
2. **`imaging.preprocess`.** Downscale (LANCZOS) only when the long side exceeds the limit, deterministic PNG, SHA-256 of the exact bytes, `PREPROCESS_VERSION` "1". It takes pixels, so the `RedactedImage` guard stays in the client.
3. **`cache.py` and `config.CACHE_DIR`** (`source/.cache`, git-ignored). The SPEC §9.7 key helper only; nothing is stored or read.
4. **`gemini_client.py`.** Accepts only a `RedactedImage` (other types raise `TypeError` before any log or request). One request per call, temperature 0, JSON schema, SDK retries off. One interaction record per attempt through `interaction_log.py`, written on errors too, with no image bytes. Errors are classified (transient for 429, 5xx and timeouts; blocked; model error), scrubbed of the key and not chained to the raw SDK error. Also `list_models()` and `load_prompt()`.
5. **Small supporting changes.** `interaction_log.scrub_text`, a mypy override for `jsonschema`.
6. **Tests.** `test_gemini_schema.py`, `test_cache.py`, `test_gemini_client.py` (a fake SDK, no network) and preprocessing cases in `test_imaging.py`.
7. **Docs.** README (terms confirmation date 2026-12-05, what leaves the computer, status), SPEC change-log row, new `eval/poc.md`.

## SDK and model discovery

- `google-genai` 3.7.0 accepts `temperature`, `response_mime_type` and `response_json_schema` in `GenerateContentConfig`, `Part.from_bytes` and `models.list()`. Only the parameter names were validated; the schema was not sent to the API.
- One `models.list()` call (the key was never printed) returned 26 models that support `generateContent`. Flash candidates: `gemini-3.8-flash`, `3.7-flash`, `3.6-flash`, `3.5-flash`, `2.5-flash`; Flash-Lite and `gemini-2.5-pro` are also listed. The list does not show which are stable or on the free tier.

## Decisions and limitations

- `MODEL_NAME` in `source/.env` is still a placeholder. It must be configured before a generation request; `load_settings()` raises `ConfigError` until then.
- **Free-tier limits are unverified.** The API does not expose them and none were assumed. `eval/poc.md` has an empty table for Ali to fill from Google AI Studio.
- Server-side acceptance of the schema's size and nesting is unproven until the proof of concept runs.
- `data/redaction.json` is still empty, so no image can pass the gate. KESC_0004 needs Ali's `--detect`, preview and `--approve` first.
- Prompts are still v0 placeholders; a proof-of-concept prompt and changelog row are needed before a call.
- Not built: the extractor, retries, schema repair, cache storage, batch processing and free-form questions.

## Results

See the final report in the session. The five checks and `git diff --check` were run from `source/` after these records were added.
