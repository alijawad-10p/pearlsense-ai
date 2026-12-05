# Proof of concept: status and model discovery (SPEC §9.8, §9.10)

**Status: not run. The first extraction prompt is frozen; no request has been made.** No bill image has been sent to Gemini. This file records the preparation only. It contains no images, no API key and no model output.

## Preparation (2026-12-05)

- Ali confirmed acceptance of the current Gemini API free-tier data-use conditions on 2026-12-05 (also recorded in the README).
- First proof-of-concept bill: KESC_0004 only, and only after Ali has reviewed and approved its masked preview in `data/redaction.json`. The committed registry is `{}`. The working copy (uncommitted) holds entries for the five training bills: `KESC_0004` is approved (reviewed by Ali, 2026-12-05, one region, region hash verified on load) and the other four are unreviewed, so the gate would block them. The `RedactedImage` path for `KESC_0004` has not yet been run on the real image.
- Built and tested offline with a fake SDK client: `schemas.gemini_response_schema()` (about 11 KB, only the keywords permitted by SPEC §7.2), `imaging.preprocess` (`PREPROCESS_VERSION` 1), cache-key helpers (`cache.py`, `.cache/` git-ignored) and `gemini_client.py` (accepts only a `RedactedImage`, one request per call, one interaction record per attempt, sanitized errors, SDK retries disabled).
- SDK check: installed `google-genai` 3.7.0 accepts `generate_content(model=, contents=[Part, str], config=GenerateContentConfig(temperature=, response_mime_type=, response_json_schema=))`, `Part.from_bytes(data=, mime_type=)` and `models.list()`. `response_json_schema` is the parameter name in this version (a tested assertion).
- **Not yet proven:** that the chosen model accepts this schema's size and nesting (SPEC §7.2). It needs a real call, which waits for the approved masked KESC_0004.

## Model discovery

`client.models.list()` on 2026-12-05 returned 26 models that support `generateContent`. The list does not say which are stable, preview, or available on the free tier. Candidates (input and output token limits):

| Family | Model ID | Input / output tokens |
|---|---|---|
| Flash (newest first) | `gemini-3.8-flash` | 1,048,576 / 65,536 |
| | `gemini-3.7-flash` | 1,048,576 / 65,536 |
| | `gemini-3.6-flash` | 1,048,576 / 65,536 |
| | `gemini-3.5-flash` | 1,048,576 / 65,536 |
| | `gemini-2.5-flash` | 1,048,576 / 65,536 |
| Flash-Lite | `gemini-3.5-flash-lite`, `gemini-3.1-flash-lite`, `gemini-2.5-flash-lite` | 1,048,576 / 65,536 |
| Pro | `gemini-2.5-pro` | 1,048,576 / 65,536 |

Other listed IDs are image-generation, agent, research, Gemma and unlabelled `gemini-4-*` models, which are not candidates. No newer Pro text model appears in the list. Whether the Flash and Pro candidates are on the free tier must be checked in Google AI Studio.

`MODEL_NAME` in `source/.env` is now `gemini-3.8-flash` (set 2026-12-05, one of the IDs returned by `models.list()`). That only means the ID was listed: it has not been used for a request, and whether it is available on the free tier and accepts this schema is still unproven.

## Extraction prompt `extraction-v1` (frozen 2026-12-05, before any request)

- File `prompts/extraction.md`, SHA-256 `8fcefb3edacdd881389b8115bc21a08dbc25518e1da246617d4741edc5aa4c69`, changelog row in `prompts/CHANGELOG.md`. It must not change without a new version and row (a test enforces the hash).
- Two earlier pre-request drafts are recorded in the changelog as `extraction-v1-draft` (SHA-256 `b142c491c4b1fbaf02f9f78b8a8a753876675d30de3599e7a19f69082fa0730a`) and `extraction-v1-draft-2` (SHA-256 `59ff4fb2930963a37552bf695697575edef2f1d58292b786c99a023f25ca695d`). Both are **superseded and were never used for any request**. The first said to ignore all handwriting, which conflicted with decision A7; the second had the first A7 wording of Core Rule 5.
- Final Core Rule 5 (decision A7): a clearly readable handwritten number that represents bill information is kept, with the note `handwriting_present`; handwriting that obscures a printed value gives null with `handwriting_present`; a stamp that obscures one gives null with `stamp_overlaps_values`; identifying handwriting and non-bill annotations are ignored; a circle or tick around a printed value does not change it; PAID and bank stamps, photo overlays and watermarks are never a source of bill values. Nothing else in the prompt changed.
- Written from SPEC §9.2, the §7.1 field definitions and the organizers' guide rules only. It was **not** tuned on any bill, preview or result, and contains no bill-specific values.
- Rationale: transcribe only what is printed; exact printed signs and decimals; null (or a history payment cell of `unreadable`) whenever a value is missing or any part is doubtful; no inference, arithmetic, correction or gap-filling; a black rectangle means "not printed". The schema has no per-field confidence field, so doubt is expressed by null, `unreadable` and the `notes` codes. A confidence field would be a schema change and was not added.
- Every top-level key, every `printed_totals` key and every enum value of the schema is named in the prompt (tests in `tests/test_extraction_prompt.py`).
- The model's output is still validated locally and strictly. If the proof of concept shows the prompt needs changes, that is a new version with its own changelog row, decided from the proof-of-concept result on the training bill only.

## Free-tier limits (UNVERIFIED)

**No limit has been verified.** Not available from the API: `models.list()` returns token limits only, not requests per minute, requests per day or tokens per minute, and SPEC §9.8 says not to assume them. **To be filled in by Ali from the AI Studio rate-limit page for this project before the first call:**

| Model | Requests/min | Requests/day | Tokens/min |
|---|---|---|---|
| *(candidate 1)* | | | |
| *(candidate 2)* | | | |

## Results

Not run. When run, record here: schema accepted or the error, valid JSON and strict validation, amounts as digit strings and nulls for absent values, latency, tokens, any 429 responses, and the `record_id` of each call.
