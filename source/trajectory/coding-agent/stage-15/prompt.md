# Coding-agent prompt: stage 15, SPEC stage 7 training answers

- Tool: Claude Code (VS Code extension)
- Source: user message in the current Claude Code session, copied from the session
- Received: 2026-12-05
- Stage numbering: "Stage 15" is the label chosen for this record, following the stage-14 record. It implements the SPEC stage 7 deliverable "60 training answers". Undocumented earlier work is not reconstructed here.
- No Gemini request was made. No image was viewed. The cache was not read.
- Review status: reviewed by Ali on 2026-12-05
- The prompt is between the `~~~~` fences, unmodified.

~~~~text
Proceed with SPEC Stage 7 (training answers).

First inspect the exact Stage 7 requirements in `SPEC.md`, the existing answer-generation code and data structures, and the five validated training ground-truth files.

Then implement Stage 7 according to the SPEC:
- Produce all 60 required training answers.
- Derive answers from the validated ground truth, not cached model predictions.
- Preserve the required answer schema and exact field semantics.
- Keep uncertain or unsupported answers null where the SPEC requires it. Do not invent values.
- Add or update focused tests and validation as required.
- Do not change the extraction prompt, extraction pipeline, scoring rules, or existing evaluation reports.

Follow the established trajectory convention. Create the next coding-agent trajectory stage (Stage 15), preserving this prompt verbatim and documenting actual implementation, decisions, changed files and validation in `outcome.md`. Update `source/trajectory/INDEX.md`, leaving review status pending until I review it.

Run the relevant tests and validation, then the full test suite, Ruff, format check and strict mypy.

Do not stage, commit or push. Do not modify the two stale CSV files.

Report the exact 60-answer coverage, output locations, validation results, changed files and working-tree status. If the SPEC leaves an essential answer-generation decision ambiguous, stop and ask rather than inventing a rule.
~~~~
