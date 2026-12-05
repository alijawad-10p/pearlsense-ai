# Coding-agent prompt: stage 2, extraction contract (user label: "Stage 1")

- Tool: Claude Code (VS Code extension)
- Source: user message in the current Claude Code session, copied verbatim from the session context
- Received: 2026-12-05 05:54 PKT
- Stage numbering: the user called this "Stage 1". The work matches SPEC §20 stage 2 (`schemas.py`, `level1.py`) plus the `normalize.py` and `checks.py` parts of stage 6, so the record lives under `stage-02`. SPEC stage 1a/1b (redaction, proof of concept) are not started.
- Review status: not yet reviewed
- The prompt text is between the `~~~~` fences below, unmodified. Later instructions in this stage are appended below with their own timestamps.

~~~~text
Start Stage 1. Resolve O2 in SPEC.md using our documented per-field Level 1 scoring assumption, clearly labelled as unconfirmed by organizers.

Implement the core extraction contract:
- Pydantic models for Level 1 and internal Level 2 data
- Field normalization and validation
- Arithmetic checks that flag discrepancies without changing printed values
- Unit tests covering required fields, nulls, normalization and validation

Follow IMPLEMENTATION_PROMPT.md and SPEC.md. Keep the design minimal. Do not inspect challenge images, call Gemini, tune prompts against test bills, or build the UI yet.

Run the relevant tests and report changed files, decisions and results. Do not stage or commit.
~~~~

## Follow-up instruction, received 2026-12-05 06:04 PKT

~~~~text
Make these follow-up corrections:

1. Close O2 fully. Remove remaining instructions to ask organizers from the checklist and Stage 8. Keep our per-field scoring rule clearly labelled as an unconfirmed assumption.
2. Review the new implementation assumptions for subsidy sign, N3 credits/adjustments and L1 reconciliation. Document them in SPEC.md as implementation decisions, including known limitations.
3. Add the missing stage-02 outcome record, accurately covering the work, decisions, deviations and test results.
4. Update INDEX.md for the outcome record.

Run all checks. Do not stage or commit. Do not inspect challenge images or modify prompts.
~~~~
