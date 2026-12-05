# Coding-agent prompt: stage 14, KESC_0004 until-tier removal and the next cache-only evaluation

- Tool: Claude Code (VS Code extension)
- Source: user message in the current Claude Code session, copied from the session
- Received: 2026-12-05
- Stage numbering: "Stage 14" is the label chosen for this record, following the stage-13 record. It is not a SPEC stage. Undocumented earlier work is not reconstructed here.
- No Gemini request was made. No image was viewed in this stage.
- Review status: reviewed
- The prompt is between the `~~~~` fences, unmodified.

~~~~text
Resolve the remaining KESC_0004 until-tier ambiguity and complete the evaluation review preparation.

1. Remove the `until` tier ending 2026-07-13 from `source/tests/ground_truth/train/KESC_0004.json`. The Due Date box prints the line, but does not establish that its amount is a payable value or a late-payment tier. The Amount Due box contains only the other two tiers. Do not infer a payable value from the unlabeled amount.
2. Update SPEC documentation only if needed to explain this mapping decision. Preserve historical trajectory text; add a dated addendum to Stage 11 explaining the final decision and rationale.
3. Run ground-truth validation, evaluation tests, full tests, Ruff, format and strict mypy.
4. Run a new cache-only evaluation. Require five cache hits and zero Gemini requests. Stop on any cache miss. Do not overwrite previous reports.
5. Create a new trajectory stage with this prompt verbatim, the actual outcome and run provenance. Update INDEX.md. Keep all review statuses unchanged.
6. Return the complete Stage 13 prompt.md and outcome.md so they can be reviewed. Do not mark Stage 11, 12 or 13 reviewed.
7. Do not stage, commit or push. Do not change scoring rules, extraction prompts or pipeline behavior.

Report the exact ground-truth diff, validation, metrics, remaining non-correct slots, trajectory files and working-tree status.
~~~~
