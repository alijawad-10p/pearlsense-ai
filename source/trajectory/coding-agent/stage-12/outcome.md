# Outcome: stage 12, fresh cache-replay baseline on the corrected ground truth (agent-written summary)

- Tool: Claude Code (VS Code extension)
- Source: written by the coding agent after the run; it is a summary, not a verbatim record. The instruction is in `prompt.md`.
- Review status: reviewed
- **No Gemini request was made** (the report states 0 requests; the interaction log shows only cache-hit records for this run). No image was viewed, `.env` was not read, and no scoring rule, ground-truth file, extraction prompt or pipeline code was changed.

## Run

- **Run ID:** `2124cd12-1024-4712-97d9-162f00121baf`
- **Previous run:** `fe20e2de-ab9f-4981-a699-ad734d4a5be1` (kept; not overwritten)
- **Command:** `python evaluate.py` from `source/` (cache replay, default folders)
- **Model:** `gemini-3.8-flash` (pinned). Prompts `extraction-v1` (`8fcefb3edacd`) and `schema_repair-v1` (`926ebe0855ca`) and response schema `a07e3449713f`: identical to the previous run.
- **Git:** `fb14fc2`, dirty flag true (uncommitted work in the tree).
- **Reports:** `source/eval/reports/2124cd12-1024-4712-97d9-162f00121baf.json` and `.md` (untracked, as the previous run's).

## Validation and ground truth

- The ground-truth validator reported 5 of 5 files valid, 0 problems, before the run, and the run validates all five files again before scoring.
- The report's ground-truth SHA-256 values equal the files on disk. Compared with the previous run, the hashes of IESCO_0004, KESC_0004 and KESC_0008 changed, and those of LESCO_0005 and LESCO_0006 did not. That confirms the corrected files were loaded.
- Exclusions (unchanged, three, all applied): IESCO_0004 `history[2026-06].bill`, LESCO_0005 `history[2025-07].bill`, LESCO_0006 `level1.arrears`.

## Provenance

All five bills were cache hits, 0 requests. Original interaction record IDs (cached predictions) are unchanged from the previous run:

| bill | original record | replay record (this run) |
|---|---|---|
| IESCO_0004 | `7b69322b-d30e-4cd0-a273-c9fd5537025d` | `7060e7d7-d5ba-4b9a-a923-a42b3fac9ae3` |
| KESC_0004 | `a6a8e36d-ec6b-464d-a09d-bfa0f2181249` | `519152b8-3184-482c-a8ae-dd31fd2d9686` |
| KESC_0008 | `4f348600-57db-470d-b7a9-dac07bfcb728` | `f0b33939-a488-4efb-a58e-f60b0943396c` |
| LESCO_0005 | `caea517a-74aa-4603-9c2e-0d1a17df47f6` | `e8280510-459d-4173-a6a1-80d5f326a1b0` |
| LESCO_0006 | `3671ddd0-cb62-46df-8bd1-a7eb07e6355d` | `b3197fd0-6e4f-463c-97bc-56bda7cfcc5e` |

## Results (per-field exact match, SPEC §18.4; assumption O2 is unconfirmed by the organizers)

| | slots | correct | correct null | missed | wrong | invented | accuracy | value recall |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Level 1 (new) | 104 | 94 | 9 | 0 | 1 | 0 | 99.0% | 99.0% |
| Extension (new) | 503 | 292 | 207 | 0 | 1 | 3 | 99.2% | 99.7% |
| **All (new)** | 607 | 386 | 216 | 0 | 2 | 3 | **99.2%** | **99.5%** |
| All (previous) | 604 | 380 | 213 | 0 | 2 | 9 | 98.2% | 99.5% |

The slot count rose by 3 because the corrected KESC_0004 file adds a late tier whose three scored fields are now slots. Accuracy rose from 98.2% to 99.2%. Value recall is unchanged at 99.5%, because the 2 wrong slots are unchanged.

| utility | accuracy (new) | accuracy (previous) | value recall (new) |
|---|---:|---:|---:|
| IESCO | 98.3% | 96.6% | 97.9% |
| KE | 98.8% | 97.1% | 100.0% |
| LESCO | 100.0% | 100.0% | 100.0% |

| bill | accuracy (new) | accuracy (previous) |
|---|---:|---:|
| IESCO_0004 | 98.3% | 96.6% |
| KESC_0004 | 97.7% | 95.3% |
| KESC_0008 | 100.0% | 99.1% |
| LESCO_0005 | 100.0% | 100.0% |
| LESCO_0006 | 100.0% | 100.0% |

## Remaining non-correct slots (5, down from 11)

| bill | field path | outcome | status |
|---|---|---|---|
| IESCO_0004 | `level1.tariff` | wrong | Confirmed model misread (`A-1a(01)` for printed `A-1A(01)`); the frozen prompt stays |
| IESCO_0004 | `printed_totals.subsidies` | wrong | Sign convention: the model applies I1's negative sign to the raw field, the ground truth keeps the printed magnitude. Level 1 is unaffected. Open decision |
| KESC_0004 | `printed_totals.net_electricity_charges` | invented | Expected under the SPEC §11.3 rule: the prediction holds the "for current month" amount, which the rule does not map |
| KESC_0004 | `net_metering_evidence[import_export_registers]` | invented | Open decision: only import registers are printed |
| KESC_0004 | `net_metering_evidence[net_metering_label]` | invented | No label heading is printed; likely a model over-reach |

Resolved by the ground-truth corrections (no longer in the table): IESCO_0004 `net_pct` and `taxes_pct`; KESC_0004 until-tier `date_to` and `payable`, and `total_electricity_charges`; KESC_0008 `total_electricity_charges`.

## Notes

- The report contains no extracted bill values. A scan of the 153 distinct numeric strings in the ground truth found none in the JSON or Markdown report.
- The scoring hash differs from the previous run because it covers the per-slot outcomes, which changed with the ground truth. The scoring code is unchanged.
- The KESC_0008 until tier (see stage 11) is still absent from the ground truth, so it is not scored.
