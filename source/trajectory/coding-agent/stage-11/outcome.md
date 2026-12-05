# Outcome: stage 11, image review of evaluation discrepancies and ground-truth corrections (agent-written summary)

- Tool: Claude Code (VS Code extension)
- Source: written by the coding agent after the work; it is a summary, not a verbatim record. The instructions are in `prompt.md`.
- Review status: reviewed
- Stage numbering: see `prompt.md`. **No Gemini request was made.** Only the approved masked previews of IESCO_0004, KESC_0004 and KESC_0008, and enlarged crops of them, were viewed. No original image was viewed for this work. The cache was not read in this step, `.env` was not read, and the `extraction-v1` prompt, the scoring code and the redaction registry were not changed.

## Findings from the image review

| # | Question | Finding | Confidence |
|---|---|---|---|
| 1 | IESCO_0004 tariff | `A-1A(01)` with a capital A (8x crop). The cached `A-1a(01)` is a model misread | High |
| 2 | IESCO_0004 percentages | Printed in the row labels: "Net Electricity Charges 84.76 %" and "Taxes 15.24 %" | High |
| 3 | KESC_0004 totals | Printed labels are "Electricity Charges" = 38,098.01 and "Electricity Charges for current month" = 45,570.25. No "Total Electricity Charges" and no "Net Electricity Charges" is printed | High on labels and amounts |
| 4 | KESC_0004 until tier | Printed: the Due Date box shows "Till 13-Jul-2026 Rs.0.00" beside "Till 14-Jul-26-16-Jul-26 Rs.0.00". It is not a model inference | High |
| 5 | KESC_0004 net-metering label | No label or connection heading. Printed items are customer type NM, the "Net Metering Benefit" line label, and a Message Board paragraph mentioning net metering | Medium (no heading); low (paragraph) |
| 6 | KESC_0004 import registers | "Import Energy Off Peak" and "Import Energy Peak" registers are printed; no export register is printed. Whether import-only registers qualify was left to the user | High on what is printed |
| 7 | KESC_0008 total | "Electricity Charges" = 2,860.62 is printed; "Total Electricity Charges" is not | High |

Side finding, not asked: the KESC_0008 Due Date box prints "Till 21-Apr-2026 Rs.286.06" beside "Till 22-Apr - 24-Apr Rs.143.03". The ground truth has no until tier for that bill. It was left unchanged by instruction, and its mapping was not guessed.

## Decisions made by the user

- IESCO_0004: add the two percentages; keep the tariff `A-1A(01)`.
- KESC_0004: add the until tier (`date_to` 2026-07-13, surcharge `"0"`, payable `"0"`); map "Electricity Charges" to `total_electricity_charges`; keep `net_electricity_charges` null; do not add `net_metering_label` or `import_export_registers` evidence.
- KESC_0008: map "Electricity Charges" to `total_electricity_charges`; leave the until tier unchanged.
- LESCO_0005 and LESCO_0006: no change.
- KE mapping rule: "Electricity Charges for current month" does not map to `net_electricity_charges`, because it includes taxes.

## Changes made

- `source/tests/ground_truth/train/IESCO_0004.json`: `printed_totals.net_pct` = `"84.76"`, `printed_totals.taxes_pct` = `"15.24"`.
- `source/tests/ground_truth/train/KESC_0004.json`: new first late tier (until, `date_to` 2026-07-13, surcharge `"0"`, payable `"0"`, other fields null); `printed_totals.total_electricity_charges` = `"38098.01"`.
- `source/tests/ground_truth/train/KESC_0008.json`: `printed_totals.total_electricity_charges` = `"2860.62"`.
- `SPEC.md`: §3 item 13 (limited image-inspection exception), §11.3 bullet on the KE `printed_totals` mapping, one change-log row.
- Trajectory: this folder's `prompt.md` and `outcome.md`, and two `INDEX.md` rows.

## Points to flag

- The printed until-tier value is a single "Rs.0.00". The instruction sets both surcharge and payable to `"0"`. The other KESC_0004 tiers have surcharge null and payable `"0"`, so the tiers are not recorded the same way. The instruction was followed as given. The cached prediction has surcharge null for that tier, so a re-baseline will count the surcharge slot against the model.
- `net_electricity_charges` stays null in the ground truth while the cached KESC_0004 prediction holds 45,570.25 (the "for current month" amount), so that slot will stay invented in a re-baseline. That is consistent with the new SPEC rule.
- The other earlier image-inspection exceptions are not recorded in SPEC §3; only this one was authorized for recording.
- Net-metering evidence slots (import-only registers, label) are unchanged and follow the decisions above.

## Checks

The ground-truth validator and the test suite results are in the session report. The baseline was not regenerated, so run `fe20e2de-ab9f-4981-a699-ad734d4a5be1` still scores against the earlier ground truth and no longer matches the files on disk.

## Addendum, 2026-12-05: until-tier surcharge corrected to null

Written after the original outcome above, which is left as it was. It records Instruction 3 in `prompt.md`.

- **Change.** In `source/tests/ground_truth/train/KESC_0004.json`, the `until` late tier ending 2026-07-13 now has `surcharge` null. `payable` stays `"0"` and `percent` stays null. Nothing else changed.
- **Rationale (the user's).** The bill prints one Rs.0.00 amount for this tier. There is evidence for the payable amount but not for a separately printed surcharge.
- **Effect on the flags above.** The first flag in "Points to flag" (surcharge `"0"` recorded differently from the other KESC_0004 tiers) no longer applies. The until tier now has surcharge null and payable `"0"`, like the between and after tiers, and it matches the cached prediction's surcharge (null), so a re-baseline will not count that slot against the model for this reason.
- **Not done.** The baseline was not regenerated, no cache entry was read and no Gemini request was made. Review status is unchanged.

## Addendum 2, 2026-12-05: until tier removed from the KESC_0004 ground truth (final decision)

Written after the first addendum, which is left as it was. The instruction is recorded in the stage-14 `prompt.md`.

- **Final decision.** The `until` late tier ending 2026-07-13, added in this stage, is removed from `source/tests/ground_truth/train/KESC_0004.json`. The file keeps the `between` and `after` tiers only.
- **Rationale (the user's).** The Due Date box prints the line "Till 13-Jul-2026 Rs.0.00", but nothing establishes that the amount is a payable value or that the line is a late-payment tier. The Amount Due box holds only the other two tiers. No payable value is inferred from an unlabelled amount.
- **Supersedes.** The "Decisions made by the user" and "Changes made" entries above that add the until tier, and finding 4 in the table ("an actual late-payment tier"), no longer describe the ground truth. They are kept as the historical record. The first addendum's correction (surcharge to null) is superseded with them.
- **KESC_0008.** Its ground truth already has no until tier (see the side finding above), which is consistent with the SPEC §11.3 rule. No change was made to that file.
- **Review status** is unchanged.
