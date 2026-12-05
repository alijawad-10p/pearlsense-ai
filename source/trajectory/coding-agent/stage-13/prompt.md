# Coding-agent prompt: stage 13, remaining ground-truth decisions and the next cache-only evaluation

- Tool: Claude Code (VS Code extension)
- Source: user message in the current Claude Code session, copied from the session
- Received: 2026-12-05
- Stage numbering: "Stage 13" is the label chosen for this record, following the stage-12 record. It is not a SPEC stage. Undocumented earlier work is not reconstructed here.
- No Gemini request was made. Only the approved masked preview of KESC_0008 was viewed (with enlarged crops of it), as the instruction allows. No original image and no other bill was viewed.
- Review status: reviewed
- The prompt is between the `~~~~` fences, unmodified.

~~~~text
Resolve the remaining ground-truth decisions and prepare the next cache-only evaluation. Do not stage, commit or push.

**1. Apply the settled decisions**

- Update `IESCO_0004.json` so `printed_totals.subsidies` is `"-3332"`, consistent with SPEC decision I1. Update SPEC documentation if needed to make clear that this is the canonical normalized sign convention.
- Keep KESC_0004 `net_electricity_charges` null.
- Keep `import_export_registers` absent for KESC_0004 because only import registers are printed and the definition requires both import and export.
- Keep `net_metering_label` absent because there is no printed connection heading.

**2. Resolve KESC_0008 late tiers**

Inspect only the approved masked preview of KESC_0008. Check the printed wording and compare the two amounts against the existing `late_tiers` schema and the bill's base amount.

The printed amounts are PKR 286.06 and PKR 143.03, corresponding to 10% and 5% of PKR 2,860.62. Determine whether these are surcharge amounts or payable totals based on the actual printed labels and schema definitions.

- If they are clearly surcharge amounts, map them to the appropriate tier `surcharge` fields and leave `payable` null unless a payable total is explicitly printed.
- Preserve the printed date ranges accurately.
- If the image does not establish the meaning confidently, leave the ground truth unchanged and report the ambiguity. Do not guess.

Do not inspect original images or any other bills.

**3. Validate**

Run the ground-truth validator and relevant evaluation tests, then the full test suite and existing lint, formatting and strict type checks. Do not call Gemini or alter extraction prompts, scoring rules or pipeline behavior.

**4. Prepare the next evaluation**

If the ground-truth changes are justified and validation passes, run the evaluation using cache only. Require all five bills to be cache hits and zero Gemini requests. Stop on any cache miss. Generate new reports without overwriting either previous baseline.

Report aggregate metrics, per-utility and per-bill accuracy, and every remaining non-correct slot.

**5. Trajectory and review**

Create a new trajectory stage for this work using the established convention. Preserve this prompt verbatim in `prompt.md`; record actual decisions, image evidence, changed files, tests, evaluation run ID and results in `outcome.md`; update `INDEX.md`.

Also read the complete Stage 11 and Stage 12 `prompt.md` and `outcome.md` files. Return their full contents so I can review them. Do not mark their records reviewed or change their review status.

Do not reconstruct earlier undocumented work. Do not change historical trajectory text; use dated addenda where necessary.

**6. Final report**

List exact changed files, KESC_0008 evidence and mapping decision, validation results, new evaluation run ID and metrics, remaining discrepancies, trajectory files, and working-tree status. Keep all changes unstaged and uncommitted.
~~~~
