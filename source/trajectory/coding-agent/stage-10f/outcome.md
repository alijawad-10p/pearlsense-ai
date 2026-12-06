# Stage 10f outcome: small fixes and model audit

Written by the coding agent, 2026-12-06. Not reviewed. No `.env` was read, no challenge image or preview was accessed,
no model request was made, nothing was staged or committed. Only `pytest tests/test_answers.py` was run (it passes);
no other tests, lint or type checks were run.

## Small fixes

- Q4: when the printed and computed surcharge differ by less than 1, the printed figure is used and no "differs" note.
- Formatting: PKR amounts show 2 decimals; computed units and percentages show 1 decimal; printed digits are kept.
- `.gitignore` gains `/dist/` and `*.stale`; the two `output/*.stale` files were deleted.
- Privacy card: approved summary, collapsed "Privacy and detection limits" with three bullets, "How masking works"
  last line 12px below, top-aligned, no forced height. README text matches. The privacy page strip is now one line with
  the card summary.

## Model audit (code only)

- `config.DEFAULT_MODEL` is `gemini-3.5-flash-lite`; `.env` may select any of the four allowed models; anything else
  fails at start-up (app, batch, Q&A, evaluation all call `config.load_settings`; no other config path exists).
- README, implementation report, `.env.example` and the package check (`check_final_model`) name
  `gemini-3.5-flash-lite` as the final model.
- Never silent: status pill (`ui_flow.model_label`), a start-up line printed by the app, the CLI start-up lines of
  `run_batch.py` and `evaluate.py`, `model_requested` on interaction log records, and the batch summary
  ("... from cache · model X") and batch report.
- The earlier model cannot be selected by any code path. Remaining mentions are history only (SPEC change log, trajectory
  records, `eval/poc.md`, static reports in `eval/reports/` with a README noting they come from a non-submitted model).
  The cache replay of the earlier cache is no longer reproducible; `evaluate.py` replays only the active model's cache.
- Test fixtures that used the earlier model name now use allowed or clearly invalid names; `test_answers.py`
  expectations were changed to the new formatting rule (no logic change).

## Commit plan

`eval/commit-plan.md` was compared with `git status -uall`: every working-tree file is listed once, the 10f files were
added, order and dependencies are stated. No unaccounted file remains.

## Open

- `output/` is still from an earlier run by a non-submitted model; the final run with `gemini-3.5-flash-lite` needs fresh requests.
- Tests other than `test_answers.py` have not been run since these edits (the privacy strip, status pill and batch
  note tests may need expectation updates).
- The cache-replay check of `level1.csv` could not be repeated: the replay needs the earlier model name, which is gone.

## Follow-up 2 (stepper label)

- UI text only: the first stepper step shows "Upload" instead of "Decode", in the step list and in the 390 px line "Step 1 of 6 · Upload". The internal stage name stays `Decode` (`components.STEPS`, `ui_flow`, `app`); a `STEP_LABELS` map in `components.py` supplies the display text.
- Tests updated: the compact-line assertion and the step-order test in `tests/test_components.py`. The component, page and UI-flow test files pass; no other checks were run.

## Resolved (added at owner review, 2026-12-06)

- The final run with `gemini-3.5-flash-lite` was done and committed (`d9079d0`); `output/` is no longer from the earlier model.
- Tests, lint and the formatting check were run in later steps and pass, and the package check passes.
- The cache replay of `level1.csv` was repeated after the final run: the file is byte-identical across regenerations.
