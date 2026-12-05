# Outcome: stage 13, remaining ground-truth decisions and the next cache-only evaluation (agent-written summary)

- Tool: Claude Code (VS Code extension)
- Source: written by the coding agent after the work; it is a summary, not a verbatim record. The instruction is in `prompt.md`.
- Review status: reviewed
- **No Gemini request was made.** Only the approved masked preview of KESC_0008 was viewed, with enlarged crops. No original image and no other bill was viewed. The cache was read only by the evaluation replay. No extraction prompt, scoring rule or pipeline code was changed.

## Decisions applied

- IESCO_0004 `printed_totals.subsidies` changed from `"3332"` to `"-3332"`. SPEC §21.6 decision I1 now states the canonical sign: `printed_totals.subsidies` is kept negative, since the bill prints the magnitude without a sign.
- KESC_0004 `net_electricity_charges`, `import_export_registers` evidence and `net_metering_label` evidence stay absent. No change was made to the file in this stage.

## KESC_0008 late tiers: evidence and decision

Evidence from the approved masked preview (high confidence on the wording):

- The Due Date box reads "21st Apr 2026", then "Please pay within due date and save", then two lines: "Till 21-Apr-2026 Rs.286.06" and "Till 22-Apr - 24-Apr Rs.143.03". No label on those lines says surcharge or payable.
- The Amount Due box prints "Till 22-Apr - 24-Apr Rs.3,574" and "After 24-Apr Rs.3,716". These payable totals are already in the ground truth.
- The Bill Calculation table prints "Late Payment Surcharge (5%) 143.03" and "Late Payment Surcharge (10%) 286.06", "Amount Payable from 22-Apr - 24-Apr with 5% LPS 3,574" and "Amount Payable after 24-Apr-26 with 10% LPS 3,716". The ground truth already holds these as the between and after tiers (surcharge, percent and payable).
- 286.06 and 143.03 are 10% and 5% of 2,860.62, and they equal the two surcharge amounts already recorded.

Decision: **the ground truth is left unchanged.** The Due Date box amounts repeat the surcharge figures, but they sit against windows that end on and before the due date ("Till 21-Apr-2026", "Till 22-Apr - 24-Apr") under the heading "Please pay within due date and save". The image does not establish whether they are surcharges, payables or amounts saved. Mapping 286.06 to an until-tier surcharge would assert a surcharge for paying on time, which the heading argues against. The rule was: if the meaning is not established confidently, leave unchanged and report. The most plausible reading (medium confidence, not verified) is that the figures are the amounts saved by paying within each window.

**Consequence to review (not acted on).** The KESC_0004 Due Date box has the same layout: "Please pay within due date and save", then "Till 13-Jul-2026 Rs.0.00" and "Till 14-Jul-26-16-Jul-26 Rs.0.00". If these lines show amounts saved, the KESC_0004 until tier added in stage 11 (payable `"0"`) rests on the same ambiguous line, not on a labelled payable. The stage-11 tier was not changed in this stage.

## Changed files

- `source/tests/ground_truth/train/IESCO_0004.json` (`printed_totals.subsidies` only in this stage).
- `SPEC.md` (§21.6 I1 text, one change-log row).
- `source/trajectory/INDEX.md` (two rows) and this folder's two files.
- New, untracked: the two report files of the run below.

## Validation

- Ground-truth validator: 5 of 5 files valid, 0 problems.
- Evaluation and ground-truth tests: 50 passed. Full suite: 867 passed.
- `ruff check`, `ruff format --check` and `mypy .` (strict): clean.

## Evaluation run

- **Run ID:** `37fa9f04-5dcf-4de9-8251-43da06129067`. Previous runs `fe20e2de-ab9f-4981-a699-ad734d4a5be1` and `2124cd12-1024-4712-97d9-162f00121baf` are kept.
- Cache replay, `gemini-3.8-flash`, 0 requests, all five bills cache hits. Prompts and response schema hashes identical to the previous runs. Git `fb14fc2`, dirty. The report's ground-truth hashes equal the files on disk; only IESCO_0004 differs from the previous run.
- Original record IDs unchanged: IESCO_0004 `7b69322b-d30e-4cd0-a273-c9fd5537025d`, KESC_0004 `a6a8e36d-ec6b-464d-a09d-bfa0f2181249`, KESC_0008 `4f348600-57db-470d-b7a9-dac07bfcb728`, LESCO_0005 `caea517a-74aa-4603-9c2e-0d1a17df47f6`, LESCO_0006 `3671ddd0-cb62-46df-8bd1-a7eb07e6355d`.
- The same three exclusions applied.

| | slots | correct | correct null | missed | wrong | invented | accuracy | value recall |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Level 1 | 104 | 94 | 9 | 0 | 1 | 0 | 99.0% | 99.0% |
| Extension | 503 | 293 | 207 | 0 | 0 | 3 | 99.4% | 100.0% |
| **All (this run)** | 607 | 387 | 216 | 0 | 1 | 3 | **99.3%** | **99.7%** |
| All (`2124cd12…`) | 607 | 386 | 216 | 0 | 2 | 3 | 99.2% | 99.5% |
| All (`fe20e2de…`) | 604 | 380 | 213 | 0 | 2 | 9 | 98.2% | 99.5% |

| utility | accuracy | value recall |
|---|---:|---:|
| IESCO | 99.2% | 98.9% |
| KE | 98.8% | 100.0% |
| LESCO | 100.0% | 100.0% |

| bill | accuracy |
|---|---:|
| IESCO_0004 | 99.2% |
| KESC_0004 | 97.7% |
| KESC_0008 | 100.0% |
| LESCO_0005 | 100.0% |
| LESCO_0006 | 100.0% |

## Remaining non-correct slots (4)

| bill | field path | outcome | status |
|---|---|---|---|
| IESCO_0004 | `level1.tariff` | wrong | Confirmed model misread (`A-1a(01)` for printed `A-1A(01)`); frozen prompt stays |
| KESC_0004 | `printed_totals.net_electricity_charges` | invented | Expected under SPEC §11.3: the model holds the "for current month" amount |
| KESC_0004 | `net_metering_evidence[import_export_registers]` | invented | Only import registers are printed; the definition needs import and export |
| KESC_0004 | `net_metering_evidence[net_metering_label]` | invented | No connection heading is printed |

## Notes

- The report contains no extracted bill values. A scan for ground-truth numeric strings found one match, `3716`, which is a substring of the scoring hash (`cdfdb03716e9…`), not a value.
- Both remaining KESC_0004 net-metering slots are now explained by ground-truth decisions, so they are expected model over-reach, not open questions.
