# Coding-agent prompt: stage 09, Stage 08 audit fixes

- Tool: Claude Code (VS Code extension)
- Source: user message in the current Claude Code session, copied from the session transcript
- Received: 2026-12-05
- Stage numbering: "Stage 09" follows the user's stage labels (Stage 08 was the batch runner and CSV exports). The work fixes the eight defects found in the user's audit of Stage 08. No Gemini request was made, no challenge image or preview was opened, `.env` was not read and the redaction registry was not touched.
- Review status: not yet reviewed
- The prompt text is between the `~~~~` fences below, unmodified.

~~~~text
Fix all 8 defects from my audit. Use the findings above as the requirements; do not re-analyse the architecture.

1. Fix Q4 so a printed surcharge is never hidden by a null payable. Only claim no surcharge when the relevant printed payable values support it.
2. Make CSV publication atomic: write both files to temporary paths, verify them, then publish both. On failure or interruption, do not leave a partial or stale pair presented as current. Preserve unrelated output files.
3. Handle unexpected per-bill exceptions without aborting the batch. Continue processing, record the failure and stack trace in the local log, and return a controlled failure result. Handle output/report I/O errors with a controlled exit too.
4. If provider re-extraction fails, retain the valid first extraction and flag `provider_mismatch` rather than failing the bill.
5. Determine expected bills from both templates. Missing results and an empty bill set must not produce exit code 0.
6. Enforce the required 10 Level 1 and 120 Level 2 rows independently of template counts.
7. Make verification report unknown question IDs instead of raising `ValueError`.
8. Change Q8 wording for missing usable history rows to avoid claiming the bill does not print a payment amount.

Add focused regression tests for every defect, including the confirmed Q4 case and atomic-output failure cases. Update SPEC only where needed and add this prompt verbatim to the next trajectory stage.

Use synthetic fixtures and mocked responses only. Do not access challenge images, `.env` or `redaction.json`; make no Gemini requests. Run pytest, Ruff, mypy, strict trajectory validation and `git diff --check`. Leave trajectory rows pending review. Do not stage, commit, tag or push.

Report changed files, test results and any remaining limitations.
~~~~
