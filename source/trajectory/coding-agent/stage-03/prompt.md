# Coding-agent prompt: stage 03, automatic redaction (SPEC stage 1a detection)

- Tool: Claude Code (VS Code extension)
- Source: user message in the current Claude Code session, copied from the session context
- Received: 2026-12-05
- Stage numbering: "Stage 03" is the user's label for the SPEC §20 stage 1a detection work (automatic redaction), so the record lives under `stage-03`. The Stage 00, 01 and 02 records are unchanged.
- Review status: not yet reviewed
- The prompt text is between the `~~~~` fences below, unmodified.

~~~~text
Implement the automatic redaction stage using the updated SPEC v1.3. Decisions R1–R7 are approved with the defaults already documented in the discussion. Update SPEC decision statuses accordingly. Implement: 1. `pii_detect.py`: Tesseract OCR, coordinate-aware PII detection, regex and label-based name detection, preserve rules for bill data. 2. Extend `redaction.py`: proposed regions, correction support, approval and region-set hash validation. 3. CLI: `--init`, `--detect`, `--preview` with `--grid`, and `--approve`. 4. Tests using synthetic images and mocked OCR. Never use challenge images as test fixtures. 5. Keep all processing local. No external OCR or AI calls. 6. Fail closed on OCR errors, missing Tesseract, invalid approvals or changed regions. Preserve original images. Never auto-approve. Never send unredacted images to Gemini. Add a new Stage 03 trajectory prompt/outcome record. Do not alter historical Stage 01/02 records. Do not inspect, list or access the challenge folder or any challenge images. Do not stage, commit or push. Run the five project checks and report implementation, limitations and results concisely.
~~~~
