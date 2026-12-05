# Coding-agent prompt: stage 12, fresh cache-replay evaluation baseline on the corrected ground truth

- Tool: Claude Code (VS Code extension)
- Source: user message in the current Claude Code session, copied from the session
- Received: 2026-12-05
- Stage numbering: "Stage 12" is the label chosen for this record, following the stage-11 record. It is not a SPEC stage. The earlier evaluation implementation and first baseline (run `fe20e2de-ab9f-4981-a699-ad734d4a5be1`) have no record in this folder and are not reconstructed here.
- No Gemini request was made. No image was viewed.
- Review status: reviewed
- The prompt is between the `~~~~` fences, unmodified.

~~~~text
Run a fresh evaluation baseline using the existing cache and the corrected ground truth.

1. Use the pinned `gemini-3.8-flash` model.
2. Require all five training bills to be cache hits. Make zero Gemini requests. Stop if any cache miss occurs.
3. Generate new JSON and Markdown reports under a new run ID. Do not overwrite the previous baseline.
4. Compare the new results with the previous run `fe20e2de-ab9f-4981-a699-ad734d4a5be1`.
5. Report aggregate accuracy, value-only recall, per-utility accuracy, per-bill accuracy, and every remaining non-correct slot.
6. Confirm the corrected ground truth was loaded and all five files passed validation.

Capture this new baseline run in the established trajectory structure. Preserve this exact prompt in `prompt.md`, record the actual run ID, results, provenance and validation in `outcome.md`, and update `INDEX.md`. Do not reconstruct the earlier undocumented evaluation implementation.

Do not change scoring rules, ground truth, extraction prompts or pipeline code. Do not stage, commit or push.

Report the run ID, metrics, remaining discrepancies, trajectory files and working-tree status.
~~~~
