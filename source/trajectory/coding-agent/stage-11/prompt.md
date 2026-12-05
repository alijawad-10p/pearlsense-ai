# Coding-agent prompt: stage 11, image review of evaluation discrepancies and ground-truth corrections

- Tool: Claude Code (VS Code extension)
- Source: user messages in the current Claude Code session, copied from the session
- Received: 2026-12-05
- Stage numbering: "Stage 11" is the label chosen for this record, following the stage labels of the earlier records (Stage 10 was the K3 fix). It is not SPEC stage 11. Work between Stage 10 and this record (the Q7 fix, the ground-truth validator, the evaluation framework and the baseline run) has no record in this folder and is not reconstructed here.
- Scope: two instructions. The first authorized viewing the approved masked previews of three bills to resolve unresolved discrepancies of baseline run `fe20e2de-ab9f-4981-a699-ad734d4a5be1`. The second applied the approved ground-truth and documentation changes. An earlier instruction that asked for an investigation of the 11 non-correct slots from cache entries and ground truth is a separate request and is not part of this record.
- No Gemini request was made. The first instruction's work viewed only masked previews and enlarged crops of them; no original image was viewed.
- Review status: reviewed
- Each prompt is between its `~~~~` fences, unmodified, in the order received.

## Instruction 1: image review

~~~~text
Re-examine the original and approved masked bill images for these three bills:

- `IESCO_0004`
- `KESC_0004`
- `KESC_0008`

Focus only on the unresolved baseline discrepancies:

**IESCO_0004**
1. Is the printed tariff `A-1A(01)` or `A-1a(01)`?
2. Are net and tax percentages explicitly printed? If so, record their exact values. Do not infer or calculate them.

**KESC_0004**
3. Are `total_electricity_charges` and `net_electricity_charges` explicitly printed? Identify the exact labels and amounts if present.
4. Is there an actual late-payment tier ending on the due date, or did the model infer an extra tier?
5. Is a net-metering label explicitly printed?
6. Do the import-energy registers qualify as `import_export_registers` evidence under the schema's intended meaning?

**KESC_0008**
7. Is `total_electricity_charges` explicitly printed? Identify its exact label and amount if present.

Use enlarged crops where necessary. Distinguish what is clearly visible from uncertain interpretations. Do not calculate missing values or infer printed fields from other amounts.

Do not edit ground truth, scoring rules, prompts, reports, or any other files. Do not read cache entries or make Gemini requests. Do not stage or commit.

Return a concise finding for each question, with confidence and the visual evidence supporting it.
~~~~

## Instruction 2: apply the approved decisions

~~~~text
Apply the approved ground-truth decisions from the latest image review.

### Ground-truth changes

**IESCO_0004.json**
- Set `printed_totals.net_pct` to `"84.76"`.
- Set `printed_totals.taxes_pct` to `"15.24"`.
- Keep tariff as `A-1A(01)`.

**KESC_0004.json**
- Add the printed `until` late tier:
  - window: `until`
  - date_to: `2026-07-13`
  - surcharge: `"0"`
  - payable: `"0"`
  - Leave other fields null where the bill does not print a value.
- Keep `total_electricity_charges` null in ground truth? No: map the printed `Electricity Charges` subtotal (`38098.01`) to this field.
- Keep `net_electricity_charges` null.
- Do not add `net_metering_label` or `import_export_registers` evidence.

**KESC_0008.json**
- Map the printed `Electricity Charges` subtotal (`2860.62`) to `printed_totals.total_electricity_charges`.
- Leave the additional `until` tier unchanged for now. Do not guess its payable/surcharge mapping.

**LESCO_0005.json and LESCO_0006.json**
- No changes.

### Documentation
- Update SPEC with the agreed KE mapping: `Electricity Charges` maps to `printed_totals.total_electricity_charges`; `Electricity Charges for current month` does not map to `net_electricity_charges` because it includes taxes.
- Record the approved-preview image inspection exception in SPEC §3, limited to the three bills inspected and the purpose of resolving evaluation discrepancies.
- Capture this review in the established trajectory structure. Preserve the exact image-review prompt and follow-ups in the appropriate `prompt.md`; record actual findings, confidence, decisions and changes in `outcome.md`; update `INDEX.md`. Do not invent or reconstruct earlier missing records.

### Validation and constraints
- Run ground-truth validation, evaluation tests and the full test suite.
- Do not run Gemini or regenerate the baseline yet.
- Do not change extraction prompts or scoring rules.
- Do not stage or commit anything.

Report the exact files changed, ground-truth validation results, test results, and trajectory records created or updated. Flag any ambiguity rather than guessing.
~~~~

## Instruction 3: correction of the until-tier surcharge (received after the report on instruction 2)

~~~~text
Make one targeted correction to `source/tests/ground_truth/train/KESC_0004.json`.

For the newly added `until` late tier ending 2026-07-13:
- Keep `payable` as `"0"`.
- Change `surcharge` to `null`.
- Keep `percent` null.

Reason: the bill prints one Rs.0.00 amount for this tier. We have evidence for the payable amount, but not a separately printed surcharge.

Do not change anything else.

Then:
1. Run ground-truth validation.
2. Run the evaluation tests and full test suite.
3. Update the stage-11 outcome with a dated addendum recording this correction and its rationale. Preserve the original prompt and historical outcome.
4. Update the trajectory index only as needed; leave review status unchanged.

Do not regenerate the baseline, read cache entries, make Gemini requests, stage or commit.

Report the exact diff and validation results.
~~~~
