# Coding-agent prompt: stage 17, SPEC stage 9b free-form answer backend

- Tool: Claude Code (VS Code extension)
- Source: user message in the current Claude Code session, copied from the session
- Received: 2026-12-05
- Stage numbering: "Stage 17" is the label chosen for this record, following the stage-16 record. Undocumented earlier work is not reconstructed here.
- No Gemini request was made. No image was viewed. The cache was not read.
- Review status: reviewed by Ali on 2026-12-05
- The prompt is between the `~~~~` fences, unmodified.

~~~~text
Proceed with the next backend task: implement the SPEC Stage 9b freeform-answer backend.

First, inspect the exact Stage 9b requirements in `SPEC.md`, the existing answer-generation flow, `answers.py`, the prompt directory and relevant tests. In particular, inspect the current `prompts/freeform.md` placeholder and determine the intended `answers.answer_freeform` interface.

Then implement only what Stage 9b requires.

Requirements:
- Follow the SPEC's freeform answer schema, input/output semantics and constraints exactly.
- Reuse the existing answer-generation architecture where appropriate. Do not introduce unnecessary layers, frameworks or abstractions.
- Keep freeform generation separate from the existing Q1–Q12 structured answers.
- Do not change the frozen extraction prompt, extraction pipeline, ground truth, scoring rules or historical evaluation reports.
- Do not invent behavior where the SPEC is ambiguous. Stop and ask me if an essential decision is unresolved.
- Add focused tests covering normal answers, missing or uncertain information, and relevant failure cases.
- Do not make live Gemini/API requests during implementation or testing.

Follow the established trajectory convention. Create Stage 17:
- Preserve this prompt verbatim in `source/trajectory/coding-agent/stage-17/prompt.md`.
- Document actual implementation, decisions, changed files and validation in `outcome.md`.
- Add both records to `source/trajectory/INDEX.md` as pending review.
- Keep historical trajectory records unchanged.

Run focused tests, the full test suite, Ruff, format check, strict mypy and the trajectory check.

Do not modify the Streamlit UI, trajectory API/export work, synthetic fixtures or unrelated documentation in this stage.

Do not modify the two stale CSV files. Do not stage, commit or push. Do not mark any records reviewed.

Report the exact implementation, changed files, tests and validation results, trajectory status and final working-tree status. If the SPEC indicates that Stage 9b depends on another unfinished component, explain the dependency before proceeding.
~~~~

## Follow-up prompt 2026-12-05 (appended verbatim; the original prompt above is unchanged)

~~~~text
Before I review and approve Stage 17, investigate and address these three points. Keep the scope limited.

1. **Import dependency regression:** `answers.py` now imports `extractor` and `gemini_client`, causing `training_answers.py` to load them indirectly. Preserve Stage 15's separation from the extraction client, cache and Gemini SDK. Since `answer_freeform` receives a client argument, investigate whether these imports can be avoided at module-import time. Add or update a regression test proving that importing and running the training-answer generator does not load or depend on the extraction client or Gemini SDK.

2. **Computed-fact wording:** `prompts/freeform.md` says model-computed figures should be labelled "(computed by the model)". However, the facts table is calculated by our backend before the request. Correct the wording so backend-calculated facts are not attributed to the model. Preserve the distinction between calculated facts and genuine estimates.

3. **Document the two implementation decisions:** Record that months-above thresholds use the preceding W12 window, and that freeform questions have a 500-character maximum. Make clear that these are implementation decisions because the SPEC does not explicitly define them.

Do not change the agreed facts formulas, freeform interface, response contract, extraction behavior or structured Q1–Q12 answers.

Run focused tests, the full suite, Ruff, format check, strict mypy and trajectory validation.

Update the Stage 17 outcome with the actual follow-up changes. Preserve the original prompt and historical outcome text. If this requires a follow-up prompt, append it verbatim to the Stage 17 prompt record.

Keep the Stage 17 records pending review. Do not stage, commit or push.
~~~~
