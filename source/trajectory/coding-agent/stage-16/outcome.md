# Outcome: stage 16, Stage 15 review corrections (agent-written summary)

- Tool: Claude Code (VS Code extension)
- Source: written by the coding agent after the work; it is a summary, not a verbatim record. The instruction is in `prompt.md`.
- Review status: reviewed by Ali on 2026-12-05
- **No Gemini request was made.** No image was viewed and the cache was not read. Ground truth, extraction logic, prompts, evaluation scoring and the historical reports were not changed. The Stage 15 records were not edited (see "Stage 15 history").

## Changes to `source/answers.py`

1. **Q1 evidence.** The net-metered verdict is unchanged (a new helper `_is_net_metered` holds the same condition). The sentence "import and export meter registers are printed" is now added only when the bill's own `net_metering_evidence` lists `import_export_registers`, or when register classification is the only evidence the verdict has. It is no longer added beside other evidence. Decision: that fallback keeps a bill whose only evidence is its registers from getting an empty evidence list; no training bill uses it.
2. **Q1 hidden area.** The "Part of the meter area was hidden in the image" sentence is removed. Nothing replaces it, because the `area_redacted` note does not say what was masked.
3. **Q8 legible payment, unreadable bill amount.** When a payment amount is printed and the bill amount is null (the `unknown` state), the answer now says "the bill amount for <month> isn't legible, so the payment of PKR <amount> shown can't be compared with it". "The payment is not legible" remains for an unreadable payment cell. `calculations.classify_payment` is unchanged, so the state, the verdict and the order are the same.
4. **Q12 gap wording.** When no explanatory component is present, the text is now "..., and no printed component explains it." and the "These components don't fully explain the difference." sentence is omitted. When components are present (explaining the gap or not), the wording is unchanged.
5. **Q2 missing current units.** Now uses the SPEC §12.1 form: "The bill doesn't show units for the current month (<month>), so it can't be compared with the highest month."
6. **Negative units (SPEC §10).** New helper `_negative_note`. Values and calculations are unchanged. When any units used in Q6, Q7, Q9, Q10 or Q12(b) are negative, one sentence is appended: "Some of the units used here are printed as negative figures on this net-metering bill, so comparisons derived from them should not be read as gross electricity consumption." The words "on this net-metering bill" appear only when Q1 reaches the net-metered verdict. No cause (such as exports exceeding usage) is asserted. Q12(a), Q11 and Q2 carry no note, as instructed.

## Tests (`source/tests/test_answers.py`)

- Replaced `test_q1_hidden_meter_area_is_named` with `test_q1_never_claims_a_hidden_meter_area`.
- Added: Q1 registers only when listed or sole evidence; Q2 missing-data wording; Q8 legible payment beside an unreadable bill amount; Q12 no-component wording (the former assertion on "no other printed components" now asserts the new wording and the absence of the old); Q12 partial-component wording preserved; negative-unit qualification present for Q6, Q7, Q9, Q10 and Q12 on a net-metering bill, no cause asserted, and absent without negative units or the net-metering words when not net-metered.
- Full suite: 884 passed (878 before).
- `ruff check`, `ruff format --check`, `mypy .` (strict): clean.

## Regeneration

`python training_answers.py` was first run to a scratchpad file (verified, 60 rows), then run with `--replace` into `source/eval/training_answers.csv`; the two files are byte-identical. The old file was kept in the scratchpad until verification passed.

- New SHA-256: `cce5009f77a0f2a95e68860c2c62a810e69462e4f7c9a9bf96ae655fab6639dc` (previous `716e05751e961c353d9a630977d52ba8cbee52345110ffea63958c80c26527ce`, recorded in the Stage 15 outcome).
- 13 of 60 rows changed, all expected: Q1 for IESCO_0004, KESC_0004, KESC_0008, LESCO_0005, LESCO_0006; Q8 for IESCO_0004; Q12 for LESCO_0006; Q2 for LESCO_0005; and the negative-unit note on LESCO_0005 Q6, Q7, Q9, Q10, Q12. The other 47 are identical.

## `output/level2.csv`

Checked read-only. The current file contains 4 Q1 answers with the removed "meter area was hidden" sentence, so its text would differ under the new code. No other changed wording appears in it. It was **not** modified: regenerating it needs a pipeline run over the test bills (Gemini or the cache), which this task forbids. It is the user's decision whether to regenerate it later, with authorization, before submission.

## Stage 15 history

The Stage 15 records are untouched. Their outcome still names the old file hash and lists the defects now fixed (Q12 wording, Q8 June 2026 wording), as the state at that time. No Stage 15 addendum was added; this outcome records the review findings and their fixes.

## Changed files

- Modified: `source/answers.py`, `source/tests/test_answers.py`, `source/eval/training_answers.csv` (regenerated, untracked), `source/trajectory/INDEX.md` (two rows).
- New: this folder's `prompt.md` and `outcome.md`.

## Addendum 2026-12-05: Q1 register fallback

Instruction: fix the Q1 fallback that kept "import and export meter registers are printed" when registers were the only evidence for a net-metered verdict (the original text above, change 1, describes that fallback). Register presence alone does not establish both registers.

- **Change (`source/answers.py`).** New helper `_register_evidence_text`. When registers are the only evidence, the answer describes only the labels printed: both an import and an export label gives the former wording; an import label alone gives "an import meter register is printed"; otherwise (not reachable through the current classification) "the meter registers are laid out as for a net-metered connection", which makes no import or export claim. The net-metered verdict logic (`_is_net_metered`) is unchanged. When other evidence exists, registers are still not added, as before.
- **Test (`source/tests/test_answers.py`).** `test_q1_import_only_registers_do_not_claim_an_export_register`: import plus a non-export register still gives the net-metered verdict, says "an import meter register is printed", and contains no "export" and no "import and export". The existing import-plus-export test still passes.
- **Validation.** Focused tests (`test_answers.py`, `test_training_answers.py`) 65 passed; full suite 885 passed; `ruff check`, `ruff format --check` and strict `mypy .` clean.
- **Not done, as instructed.** `source/eval/training_answers.csv` (SHA-256 `cce5009f…fc`, unchanged) and `output/level2.csv` were not regenerated. None of the five training bills uses this fallback, so the training answers would not change on regeneration. No Gemini request, no cache read, no images, no change to ground truth, prompts, scoring or reports. Review status of the Stage 15 and 16 records remains pending.

## Addendum 2026-12-05: cache-only regeneration of `output/level2.csv`

Instruction: regenerate `output/level2.csv` from the cache, guarded against any Gemini request. This supersedes the statements above that `output/level2.csv` was not regenerated; it was checked then and found to contain four Q1 answers with the removed sentence.

- **Run ID:** `bc70c806-93a1-4b93-9e95-c2220f3c9518`.
- **Path used.** The production `run_batch.main` and `pipeline.process_folder` (redaction gate included), the real extractor with the frozen prompts and the real cache, run from a scratchpad driver script outside the repository. The test bills were supplied explicitly with `--bills "Challenge - 001/test/bills"`, because the runner's default folder `source/data/challenge/test/bills` is empty. No separate extraction or answer path was created.
- **Guard.** The extractor's client was a subclass of the replay-only client whose `generate()` raised a `BaseException` subclass at the first attempted request, so a cache miss would have aborted the whole run, not only failed one bill. The attempt counter was also checked after the run.
- **Scratch first.** Output, run report, interaction log and error log all went to a scratch directory; the repository's `logs/` received no new run.
- **Result.** 10 cache hits, 0 misses, 0 Gemini attempts. 10 bills ok, 0 failed, verification passed, exit code 0 (flags C7 on IESCO_0002, C8 on LESCO_0001 and LESCO_0002, as before). 120 Level 2 answers present and none empty; header, row order, bill IDs and question text identical to the previous file.
- **Row-level comparison.** Exactly four rows changed, all Q1: IESCO_0003, IESCO_0005, KESC_0002 and LESCO_0002. In each, the only change is the removal of the sentence "Part of the meter area was hidden in the image, so this rests on what is visible." The other 116 rows are byte-identical.
- **Replacement.** Only after those checks, `output/level2.csv` was replaced by a byte-identical copy of the verified scratch file. Final SHA-256: `d853bf35d4a9a14d2a8c298f9d409b4d5b9da862256c80e593d9a984823727a3`. `output/level1.csv` (the scratch Level 1 was identical to it) and both `*.stale` files were not touched. The previous `level2.csv` is kept in the scratchpad.
- **Not changed.** Source code, ground truth, prompts, evaluation scoring and reports. Review status of the Stage 15 and 16 records remains pending.

## Clarification 2026-12-05: scope of "the cache was not read"

The opening statement of this outcome, "No image was viewed and the cache was not read", applies only to the initial Stage 15 correction work (the answer-code changes, tests and training-answer regeneration) and to the Q1 register fallback addendum. It does not apply to the final addendum above. That cache-only regeneration of `output/level2.csv` **did read the real cache**: the production pipeline looked up all 10 test bills and recorded 10 cache hits and 0 misses, with 0 Gemini requests attempted. The statement "No Gemini request was made" holds for the whole record. No image was viewed by the assistant at any point; the pipeline's own redaction step loaded the test bill images as part of that run, as it does in every batch run. The same opening wording in `prompt.md` is a header written when the record was created and is left unchanged.

## Addendum 2026-12-05: commit record

- **Committed in `9ed7bf1`** ("fix: correct training answers wording and regenerate level2 from cache"): `source/answers.py`, `source/tests/test_answers.py`, `source/eval/training_answers.csv` (regenerated, SHA-256 `cce5009f77a0f2a95e68860c2c62a810e69462e4f7c9a9bf96ae655fab6639dc`), `output/level2.csv` (SHA-256 `d853bf35d4a9a14d2a8c298f9d409b4d5b9da862256c80e593d9a984823727a3`), this folder's `prompt.md` and `outcome.md`, and the two Stage 16 rows of `source/trajectory/INDEX.md`.
- **Stage 16 state as committed.** `source/answers.py` in this commit has the Stage 16 changes only; the free-form code came later in `19c1f77` (Stage 17). `output/level1.csv` and both `*.stale` files were not part of the commit.
- **Verification.** The staged tree was exported and checked before the commit: 843 tests passed and 42 were skipped there (the skips need git-ignored local resources; the full working tree ran all 885), `ruff check`, `ruff format --check`, strict `mypy` and the trajectory check clean.
- The review state (reviewed by Ali, 2026-12-05) is unchanged. The original text and the earlier addenda are unchanged. The INDEX `git_commit` column was set to this hash in the commit that records the references.
