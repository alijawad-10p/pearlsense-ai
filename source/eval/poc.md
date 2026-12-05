# Proof of concept: status and model discovery (SPEC §9.8, §9.10)

**Status: the proof of concept met its exit criterion on 2026-12-05: the fourth request for `KESC_0004` returned a response that passed strict local validation.** Only the masked, approved `KESC_0004` was sent (four requests in total). This file contains no images, no API key and no raw model output values.

## Preparation (2026-12-05)

- Ali confirmed acceptance of the current Gemini API free-tier data-use conditions on 2026-12-05 (also recorded in the README).
- First proof-of-concept bill: KESC_0004 only (a net-metering KE bill: SPEC §4.2 and H6 correct the earlier description, a user-reviewed finding), and only after Ali has reviewed and approved its masked preview in `data/redaction.json`. The committed registry is `{}`. The working copy (uncommitted) holds entries for the five training bills: `KESC_0004` is approved (reviewed by Ali, 2026-12-05, one region, region hash verified on load) and the other four are unreviewed, so the gate would block them. The `RedactedImage` path for `KESC_0004` has not yet been run on the real image.
- Built and tested offline with a fake SDK client: `schemas.gemini_response_schema()` (compact, about 5.4 KB, only the keywords permitted by SPEC §7.2), `imaging.preprocess` (`PREPROCESS_VERSION` 1), cache-key helpers (`cache.py`, `.cache/` git-ignored) and `gemini_client.py` (accepts only a `RedactedImage`, one request per call, one interaction record per attempt, sanitized errors, SDK retries disabled).
- SDK check: installed `google-genai` 3.7.0 accepts `generate_content(model=, contents=[Part, str], config=GenerateContentConfig(temperature=, response_mime_type=, response_json_schema=))`, `Part.from_bytes(data=, mime_type=)` and `models.list()`. `response_json_schema` is the parameter name in this version (a tested assertion).
- **Proven later (request 4):** the chosen model accepted the compact schema and returned a strictly valid response (see Results). The first, verbose schema was rejected by the server (attempt 2).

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

`MODEL_NAME` in `source/.env` is now `gemini-3.8-flash` (set 2026-12-05, one of the IDs returned by `models.list()`). That only means the ID was listed when set. It was later used for four requests (see Results) and accepted the compact schema; whether it is on the free tier, and its limits, remain unverified.

## Extraction prompt `extraction-v1` (frozen 2026-12-05, before any request)

- File `prompts/extraction.md`, SHA-256 `8fcefb3edacdd881389b8115bc21a08dbc25518e1da246617d4741edc5aa4c69`, changelog row in `prompts/CHANGELOG.md`. It must not change without a new version and row (a test enforces the hash).
- Two earlier pre-request drafts are recorded in the changelog as `extraction-v1-draft` (SHA-256 `b142c491c4b1fbaf02f9f78b8a8a753876675d30de3599e7a19f69082fa0730a`) and `extraction-v1-draft-2` (SHA-256 `59ff4fb2930963a37552bf695697575edef2f1d58292b786c99a023f25ca695d`). Both are **superseded and were never used for any request**. The first said to ignore all handwriting, which conflicted with decision A7; the second had the first A7 wording of Core Rule 5.
- Final Core Rule 5 (decision A7): a clearly readable handwritten number that represents bill information is kept, with the note `handwriting_present`; handwriting that obscures a printed value gives null with `handwriting_present`; a stamp that obscures one gives null with `stamp_overlaps_values`; identifying handwriting and non-bill annotations are ignored; a circle or tick around a printed value does not change it; PAID and bank stamps, photo overlays and watermarks are never a source of bill values. Nothing else in the prompt changed.
- Written from SPEC §9.2, the §7.1 field definitions and the organizers' guide rules only. It was **not** tuned on any bill, preview or result, and contains no bill-specific values.
- Rationale: transcribe only what is printed; exact printed signs and decimals; null (or a history payment cell of `unreadable`) whenever a value is missing or any part is doubtful; no inference, arithmetic, correction or gap-filling; a black rectangle means "not printed". The schema has no per-field confidence field, so doubt is expressed by null, `unreadable` and the `notes` codes. A confidence field would be a schema change and was not added.
- Every top-level key, every `printed_totals` key and every enum value of the schema is named in the prompt (tests in `tests/test_extraction_prompt.py`).
- The model's output is still validated locally and strictly. If the proof of concept shows the prompt needs changes, that is a new version with its own changelog row, decided from the proof-of-concept result on the training bill only.

## Request attempts and schema fallback 1

Four requests have been made (the fourth is under Results), each for `KESC_0004` only, through the approved redaction gate, with `gemini-3.8-flash`, `extraction-v1` and the generated schema. The raw logs stay local in `source/logs/llm_calls.jsonl` (git-ignored).

| Attempt | Schema | Outcome |
|---|---|---|
| 1 | verbose, SHA-256 `581aad5aeeffcbf4663db0426174d1684571b7a0003dad7169129d576fdc29a4`, 11,441 bytes | HTTP 503, "model is currently experiencing high demand" (transient); about 5.9 s |
| 2 | same | HTTP 400, "the specified schema produces a constraint that has too many states for serving"; about 4.0 s. The server rejected the schema before running the model. |
| 3 | compact, SHA-256 `a07e3449713f4f89f274cb49d62d75409aff1162c1f9c2d1dcd7dd1b5c768edb`, 5,390 bytes | Accepted by the server: finish `STOP`, about 109.5 s, 3,526 prompt, 1,567 output and 6,931 total tokens. Strict local validation failed with one error (a tax label with an ASCII punctuation character outside the old `Label` allowlist); fixed afterwards by widening `Label` (SPEC §7.1). No repair or further request was made. |

Attempts 1 and 2 produced no response text, token usage or validation result.

**Fallback 1 (SPEC §9.10 step 4)**, applied before attempt 3, which the server accepted. `gemini_response_schema()` now omits descriptions, titles and array `maxItems`, and keeps required keys, inlined object structure, nullability as type arrays, string amounts, enums and `format: date`. New schema: 5,390 bytes, SHA-256 `a07e3449713f4f89f274cb49d62d75409aff1162c1f9c2d1dcd7dd1b5c768edb`. The internal models, local validation, the prompt (`extraction-v1`, unchanged hash) and Level 1 and Level 2 logic are unchanged. The compact schema was accepted by the server in attempt 3, so the remaining fallbacks (flattening `printed_totals`, then JSON mode without a schema) were not needed.

## Free-tier limits (UNVERIFIED)

**No limit has been verified.** Not available from the API: `models.list()` returns token limits only, not requests per minute, requests per day or tokens per minute, and SPEC §9.8 says not to assume them. **To be filled in by Ali from the AI Studio rate-limit page for this project before the first call:**

| Model | Requests/min | Requests/day | Tokens/min |
|---|---|---|---|
| *(candidate 1)* | | | |
| *(candidate 2)* | | | |

## Results

### Request 4 (successful, strict validation passed)

Made after the label-pattern fix and the identity documentation. Same bill, model, prompt and schema as attempt 3; the only change was the local `Label` validator (SPEC §7.1), which is not sent to the provider.

| Item | Value |
|---|---|
| Bill / input | `KESC_0004`, the approved masked image through the redaction gate (1 mask); masked image SHA-256 starts `2c9d8b5a19bd`, unchanged from attempt 3 |
| Model | `gemini-3.8-flash` (the response reported the same ID), SDK `google-genai` 3.7.0 |
| Prompt | `extraction-v1`, SHA-256 `8fcefb3edacdd881389b8115bc21a08dbc25518e1da246617d4741edc5aa4c69` (unchanged) |
| Response schema | compact, SHA-256 `a07e3449713f4f89f274cb49d62d75409aff1162c1f9c2d1dcd7dd1b5c768edb` (unchanged) |
| Settings | temperature 0, `response_mime_type` `application/json`, one attempt, SDK retries off, no repair |
| Outcome | `ok`, finish reason `STOP`, no HTTP error |
| Latency | 61,980 ms (attempt 3: 109,547 ms) |
| Tokens | 3,526 prompt, 1,548 output, 7,101 total (attempt 3: 3,526 / 1,567 / 6,931). Total exceeds prompt plus output; the difference is not broken down by the API response we log. |
| Strict validation | `ExtractedBill.model_validate_json` passed, zero errors |
| `record_id` | `d55987de-f9cd-455b-9b70-bd67890f7d0d` |

**Field and null counts** (computed locally from the logged response; values not recorded here). The response has all 25 top-level keys, none null. It contains 211 leaf values: 148 non-null and 63 null. Lists: 4 registers, 7 charges, 2 taxes, 3 late-payment tiers, 13 history months, 3 payment-history entries, 3 net-metering evidence codes, 1 note. `printed_totals` has 19 keys, 12 of them null. Attempt 3 for comparison (it failed validation on one tax label): 212 leaves, 151 non-null, 61 null, and 10 null `printed_totals` keys. The two additional null `printed_totals` keys in request 4 are `net_electricity_charges` and `taxes_combined`.

**Net-metering evidence codes.** Attempt 3 returned four codes: `customer_type_nm`, `net_metering_label`, `net_metering_benefit_line`, `import_export_registers`. Request 4 returned three: `customer_type_nm`, `net_metering_benefit_line`, `import_export_registers`. `net_metering_label` was dropped, so the evidence list is not identical between two runs at temperature 0 with the same inputs. The three remaining codes still support a net-metering reading.

**Consistency with user-provided evidence (not ground-truth verification).** The response is consistent with the four values the user supplied from their own local review of the masked `KESC_0004` (table below): bill month `2026-06`, customer type `NM`, the net-metering benefit amount −114,640.13 and current-month charges 45,570.25 all appear in the response, as did the same four in attempt 3. This is agreement with user-provided evidence only. No AI agent inspected the image, and the other values were not checked against the bill, so the result does not show the extraction is correct.

**Exit criterion.** SPEC §9.10: the model accepted the schema and returned a response that validates strictly on the training bill. This is met. It does not show accuracy, repeatability or behaviour on other bills.

**Limits of this result.** One bill, one run per outcome; run-to-run variation was seen in evidence codes and null counts; free-tier limits remain unverified (table above); no 429 response occurred in four requests; the interaction log holds five records (four requests plus one validation record for attempt 3).

## Identity check on the first response (user-provided evidence)

The returned net-metering evidence conflicted with the earlier SPEC description of KESC_0004 as a standard bill. The user then reviewed the masked KESC_0004 preview locally and supplied a transcription of it (the transcription's heading said KESC_0008; the user clarified that its source was the masked KESC_0004 image). The user states that it matches the Gemini response. The values recorded from it are:

| Item | User-provided value |
|---|---|
| Bill month | Jun-26 (`2026-06`) |
| Customer type | NM |
| Net Metering Benefit | −114,640.13 |
| Current-month charges | 45,570.25 |

These are user-provided anchors for KESC_0004. No AI agent inspected the image or independently verified them; the full transcription is not copied here, and the "amount due 0" and "import registers" notes in SPEC §4.2 come from the earlier planning notes, not from this transcription. SPEC §4.2 and H6 record the correction. The agent's only comparison was between the user's values and the API response in the local log, and it is not a verification of the bill. The proof-of-concept exit criterion was later met by request 4 (see Results).
