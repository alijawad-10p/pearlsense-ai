# Coding-agent prompt: stage 04, Gemini preparation (SPEC stage 1b preparation)

- Tool: Claude Code (VS Code extension)
- Source: user message in the current Claude Code session, copied from the session context
- Received: 2026-12-05
- Stage numbering: "Stage 04" follows the user's stage labels (Stage 03 was automatic redaction). The work is the preparation for SPEC §20 stage 1b (proof of concept); no bill image was sent. The Stage 00 to 03 records are unchanged.
- Review status: not yet reviewed
- The prompt text is between the `~~~~` fences below, unmodified.

~~~~text
Begin the Gemini integration preparation and proof-of-concept milestone.

Decisions:
- Ali has confirmed acceptance of the current Gemini API free-tier data-use conditions on 2026-12-05.
- First proof of concept: KESC_0004 only.
- Only a locally redacted, explicitly reviewed and approved `RedactedImage` may reach Gemini.
- Never access or send the original bill image.

Implement:
1. `gemini_response_schema()` using only the schema keywords permitted by SPEC §7.2, with tests.
2. Image preprocessing in `imaging.py`: resize, PNG encoding, masked-image SHA-256 and `PREPROCESS_VERSION`.
3. Cache-key helpers and `.cache/` configuration.
4. A thin Gemini client wrapper accepting only `RedactedImage`, with sanitized errors and every attempt logged through `interaction_log.py`.
5. Mocked-client tests. Do not send bill images yet.
6. Validate SDK parameter names against installed `google-genai` 3.7.0.
7. Use `client.models.list()` to discover valid model IDs and record the available Flash/Pro candidates and free-tier limits in `eval/poc.md`. Never expose the API key.
8. Update the README with the user's terms confirmation date and relevant disclosure.

Do not implement the full extractor, schema repair, batch processing or free-form questions yet.

Do not access, list, open or inspect the challenge folder or images. Do not stage, commit or push.

Run all five project checks and report implementation, model discovery, limitations and results. Stop before sending any bill image to Gemini.
~~~~
