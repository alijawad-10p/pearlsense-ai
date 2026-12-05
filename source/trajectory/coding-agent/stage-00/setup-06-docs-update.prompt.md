# Coding-agent prompt: update SPEC and implementation prompt with decisions (task 6)

- Tool: Claude Code (VS Code extension)
- Source: user message in the current Claude Code session, copied verbatim from the session context
- Review status: not yet reviewed
- The prompt text is between the `~~~~` fences below, unmodified. The outcome is recorded separately in `setup-06-docs-update.outcome.md`.

~~~~text
Update `SPEC.md` and `IMPLEMENTATION_PROMPT.md` to resolve the identified contradictions and align the implementation plan with these decisions:

1. **Privacy:** No further external-agent inspection of challenge images. Image review and masking remain manual and local. Document earlier planning-time image inspection honestly. Never send unreviewed images to Gemini.
2. **Trajectory:** Normal checks allow pending reviews but enforce structural and privacy checks. Strict checks require all applicable records reviewed.
3. **Decisions:** Accept provisional A1, A2, A4, A6 and A7 defaults. Keep A3 provisional until training evaluation. Ask organizers O2 once; use the documented default if unanswered.
4. **Evaluation:** Freeze extraction prompts before test-set evaluation. Fix code defects, but do not tune prompts against test results.
5. **Upload:** Keep the redaction gate and clearly explain its limitation in the UI and README.
6. **UI:** Keep four sidebar destinations, with progress and overview as Dashboard states.
7. **Scope:** Prioritize extraction, validation, both CSV exports, tests, README and a functional polished UI. Cut optional evaluation runs, extensive screenshot testing and demo polish first.
8. **Hygiene:** Add `venv/` and `demo/raw/` to `.gitignore`.
9. **Submission:** Include public GitHub setup and push in the plan, but do not push without my approval.

Make only necessary documentation and planning changes. Preserve historical trajectory records and prompts unchanged. Do not inspect challenge images, modify application code, install dependencies, or commit anything.

Report changed files, unresolved blockers and the next implementation step. Keep the report concise.
~~~~
