# Outcome: stage 14, KESC_0004 until-tier removal and the next cache-only evaluation (agent-written summary)

- Tool: Claude Code (VS Code extension)
- Source: written by the coding agent after the work; it is a summary, not a verbatim record. The instruction is in `prompt.md`.
- Review status: reviewed
- **No Gemini request was made.** No image was viewed in this stage. The cache was read only by the evaluation replay. No scoring rule, extraction prompt or pipeline code was changed.

## Decision and changes

- **Decision (the user's).** Remove the `until` tier ending 2026-07-13 from the KESC_0004 ground truth. The Due Date box prints the line, but nothing establishes that its amount is a payable value or that the line is a late-payment tier. The Amount Due box holds only the other two tiers. No payable value is inferred from an unlabelled amount.
- **Ground-truth diff.** `source/tests/ground_truth/train/KESC_0004.json`: the first `late_tiers` entry (window `until`, `date_to` 2026-07-13, surcharge null, percent null, payable `"0"`, `date_from` null) was deleted. Nothing else changed. The file keeps the `between` and `after` tiers.
- **SPEC.** §11.3 has a new bullet on KE late tiers: a tier is recorded only where the bill labels its amount (the Amount Due box lines and the Bill Calculation "Amount Payable" and "Late Payment Surcharge" lines); the unlabelled Due Date box "Till <date> Rs.<amount>" lines are not recorded and nothing is inferred from them. One change-log row.
- **Stage 11 outcome.** A dated "Addendum 2" records the final decision. The original text and the first addendum are unchanged. The addendum notes that KESC_0008 already has no until tier, which is consistent with the rule, and that no change was made to it.
- **Changed files:** `source/tests/ground_truth/train/KESC_0004.json`, `SPEC.md`, `source/trajectory/coding-agent/stage-11/outcome.md` (addendum), `source/trajectory/INDEX.md`, and this folder's two files. New, untracked: the run's two report files.

## Validation

- Ground-truth validator: 5 of 5 files valid, 0 problems.
- Evaluation and ground-truth tests: 50 passed. Full suite: 867 passed.
- `ruff check`, `ruff format --check` and `mypy .` (strict): clean.

## Evaluation run

- **Run ID:** `e45e7287-bb7d-4a0b-a911-66b671f64a30`. Earlier runs `fe20e2de-ab9f-4981-a699-ad734d4a5be1`, `2124cd12-1024-4712-97d9-162f00121baf` and `37fa9f04-5dcf-4de9-8251-43da06129067` are kept.
- Cache replay, `gemini-3.8-flash`, 0 requests, five of five cache hits. Prompt hashes and response schema hash are identical to the earlier runs. Git `fb14fc2`, dirty. The report's ground-truth hashes equal the files on disk; only KESC_0004 differs from run `37fa9f04…`.
- Original record IDs unchanged: IESCO_0004 `7b69322b-d30e-4cd0-a273-c9fd5537025d`, KESC_0004 `a6a8e36d-ec6b-464d-a09d-bfa0f2181249`, KESC_0008 `4f348600-57db-470d-b7a9-dac07bfcb728`, LESCO_0005 `caea517a-74aa-4603-9c2e-0d1a17df47f6`, LESCO_0006 `3671ddd0-cb62-46df-8bd1-a7eb07e6355d`.
- Replay record IDs: IESCO_0004 `2a3027c0-0e04-4264-961a-3fb57dbfb906`, KESC_0004 `d957c858-c09b-4b3e-9126-6a946e09c779`, KESC_0008 `34175cbb-4dd1-4c17-b5b5-313ec7508b6c`, LESCO_0005 `343233ed-1919-4dd3-9deb-d3c864a9b5a5`, LESCO_0006 `5a8f7080-0588-4efb-961a-2af689ccf95d`.
- The same three exclusions applied.

| | slots | correct | correct null | missed | wrong | invented | accuracy | value recall |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Level 1 | 104 | 94 | 9 | 0 | 1 | 0 | 99.0% | 99.0% |
| Extension | 500 | 291 | 204 | 0 | 0 | 5 | 99.0% | 100.0% |
| **All (this run)** | 604 | 385 | 213 | 0 | 1 | 5 | **99.0%** | **99.7%** |
| All (`37fa9f04…`) | 607 | 387 | 216 | 0 | 1 | 3 | 99.3% | 99.7% |
| All (`2124cd12…`) | 607 | 386 | 216 | 0 | 2 | 3 | 99.2% | 99.5% |
| All (`fe20e2de…`) | 604 | 380 | 213 | 0 | 2 | 9 | 98.2% | 99.5% |

| utility | accuracy | value recall |
|---|---:|---:|
| IESCO | 99.2% | 98.9% |
| KE | 97.9% | 100.0% |
| LESCO | 100.0% | 100.0% |

| bill | accuracy |
|---|---:|
| IESCO_0004 | 99.2% |
| KESC_0004 | 96.1% |
| KESC_0008 | 100.0% |
| LESCO_0005 | 100.0% |
| LESCO_0006 | 100.0% |

## Remaining non-correct slots (6)

| bill | field path | outcome | status |
|---|---|---|---|
| IESCO_0004 | `level1.tariff` | wrong | Confirmed model misread (`A-1a(01)` for printed `A-1A(01)`); frozen prompt stays |
| KESC_0004 | `late_tiers[until].date_to` | invented | The model extracts the Due Date box line as an until tier; the ground truth no longer records it (SPEC §11.3) |
| KESC_0004 | `late_tiers[until].payable` | invented | Same tier |
| KESC_0004 | `printed_totals.net_electricity_charges` | invented | Expected under SPEC §11.3: the model holds the "for current month" amount |
| KESC_0004 | `net_metering_evidence[import_export_registers]` | invented | Only import registers are printed; the definition needs import and export |
| KESC_0004 | `net_metering_evidence[net_metering_label]` | invented | No connection heading is printed |

## Notes

- Removing the tier lowers the headline accuracy from 99.3% to 99.0% because the model's until tier is again scored as invented (two slots). The extraction prompt is frozen, so these stay as known results. Nothing in the evaluation was changed to hide them.
- The report contains no extracted bill values. A scan of the 153 distinct numeric strings in the ground truth found none in the JSON or Markdown report.
