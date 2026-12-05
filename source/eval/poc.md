# Proof of concept: status and model discovery (SPEC §9.8, §9.10)

**Status: not run.** No bill image has been sent to Gemini. This file records the preparation only. It contains no images, no API key and no model output.

## Preparation (2026-12-05)

- Ali confirmed acceptance of the current Gemini API free-tier data-use conditions on 2026-12-05 (also recorded in the README).
- First proof-of-concept bill: KESC_0004 only, and only after Ali has reviewed and approved its masked preview in `data/redaction.json`. Today the registry is empty, so the gate blocks every image.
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

`MODEL_NAME` in `source/.env` is still a placeholder (checked 2026-12-05 without printing the file), so it is not a listed model ID. It must be configured with a model ID from the list above before any generation request: `config.load_settings()` raises `ConfigError: MODEL_NAME` until then, so a request cannot be built.

## Free-tier limits (UNVERIFIED)

**No limit has been verified.** Not available from the API: `models.list()` returns token limits only, not requests per minute, requests per day or tokens per minute, and SPEC §9.8 says not to assume them. **To be filled in by Ali from the AI Studio rate-limit page for this project before the first call:**

| Model | Requests/min | Requests/day | Tokens/min |
|---|---|---|---|
| *(candidate 1)* | | | |
| *(candidate 2)* | | | |

## Results

Not run. When run, record here: schema accepted or the error, valid JSON and strict validation, amounts as digit strings and nulls for absent values, latency, tokens, any 429 responses, and the `record_id` of each call.
