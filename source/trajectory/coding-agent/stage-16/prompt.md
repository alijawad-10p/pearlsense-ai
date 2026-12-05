# Coding-agent prompt: stage 16, Stage 15 review corrections

- Tool: Claude Code (VS Code extension)
- Source: user message in the current Claude Code session, copied from the session
- Received: 2026-12-05
- Stage numbering: "Stage 16" is the label chosen for this record, following the stage-15 record. Undocumented earlier work is not reconstructed here.
- No Gemini request was made. No image was viewed. The cache was not read.
- Review status: reviewed by Ali on 2026-12-05
- The prompt is between the `~~~~` fences, unmodified.

~~~~text
Proceed with the Stage 15 review corrections. Keep this focused; do not expand the scope.

### 1. Correct Q1 evidence wording
- For KESC_0004 and LESCO_0005, remove the unsupported statement that both import and export registers are printed.
- Preserve the net-metered verdict and its supported evidence.
- For IESCO_0004, KESC_0008 and LESCO_0006, remove the claim that the meter area was hidden. The `area_redacted` note does not identify which area was redacted.
- Keep the remaining Q1 wording and classification logic unchanged.

### 2. Correct IESCO_0004 Q8
The June 2026 payment is legible and is PKR 3,600. The uncertain field is the bill amount, not the payment.

Correct the answer so it does not say the payment is illegible. Preserve the distinction between a visible payment and whether it fully covered the bill.

### 3. Fix LESCO_0006 Q12 wording
In `_gap_text_q12` in `answers.py`, replace the defective "the printed components are no other printed components" wording when no explanatory components are present.

Use clear wording that states no printed component explains the difference. Remove the redundant "These components don't fully explain the difference" sentence in that case.

Add a focused regression test. Preserve existing behavior for bills where explanatory components are present.

### 4. Correct LESCO_0005 Q2 wording
Make the missing-current-month-units answer consistent with the SPEC §12.1 missing-data wording.

### 5. LESCO_0005 negative history values
Do not exclude, recalculate, or otherwise change negative values. SPEC §10 says to retain them as printed.

Where Q6, Q7, Q9, Q10 or Q12(b) uses negative history units, add a concise qualification explaining that the values are printed negative figures on a net-metering bill and derived comparisons should not be interpreted as gross electricity consumption.

Do not assert that exports exceed usage unless that is explicitly established by the ground truth or bill.

### 6. Regenerate and validate
- Regenerate `source/eval/training_answers.csv` through `training_answers.py`, not by manually editing the CSV.
- Preserve the existing output unless regeneration has been verified.
- Run focused tests, the full suite, Ruff, format check and strict mypy.
- Check whether the Q12 wording change affects `output/level2.csv`. Do not regenerate or modify it unless the actual generated test answer is affected and regeneration is necessary.
- Do not change ground truth, extraction logic, prompts, evaluation scoring or historical reports.

### 7. Trajectory
Create Stage 16 using the established trajectory convention:
- Preserve this prompt verbatim in `prompt.md`.
- Record actual changes, decisions, tests and validation in `outcome.md`.
- Add both records to `source/trajectory/INDEX.md` as pending review.
- Preserve Stage 15 history; do not rewrite its original outcome. Add a dated addendum to Stage 15 only if needed to record the review findings.

### Constraints
- No Gemini requests.
- Do not read the cache or inspect bill images.
- Do not modify the two `output/*.csv.stale` files.
- Do not stage, commit or push.
- Do not mark trajectory records reviewed.

Report the corrected answers, exact changed files, test results, generated CSV hash and final working-tree status. Stop and ask if an essential decision cannot be resolved from the existing SPEC and instructions.
~~~~

## Clarification 2026-12-05: cache and image statements in the header

This section is outside the verbatim prompt above and does not change it.

- The original Stage 16 instruction (the prompt between the fences) prohibited cache access and image inspection during the initial correction work and the later Q1 register fallback correction. The header line "No Gemini request was made. No image was viewed. The cache was not read." describes that work.
- The later, separately authorized cache-only regeneration of `output/level2.csv` did read the real cache: 10 cache hits, 0 misses and 0 Gemini requests. It is documented in the final addendum of `outcome.md`.
- No person visually inspected bill images during Stage 16. The batch pipeline in that later run did load the test bill images as part of its normal redaction step.
- "No Gemini request was made" holds for the whole of Stage 16.
