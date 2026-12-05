# Coding-agent outcome: stage 09, Stage 08 audit fixes

- Tool: Claude Code (VS Code extension)
- Source: agent-written summary of the session's result
- Review status: not yet reviewed

## What changed

1. **Q4** (`answers.py`): "no surcharge" is claimed only if no printed surcharge is positive and every tier has a printed payable of 0 or less. A printed surcharge with a null payable is listed.
2. **Atomic publication** (`exporter.py`, `run_batch.py`): both files are written to temporary names, verified, then renamed into place; a failure, verification problem or interruption publishes neither and removes the temporaries, and a failed second rename removes the first file. At the start of a run, an earlier `level1.csv` and `level2.csv` are moved aside as `*.stale`. Other files are untouched.
3. **Unexpected errors** (`pipeline.py`, `run_batch.py`): `process_folder` catches an unexpected exception per bill, writes frames and the exception type (message withheld) to `logs/errors.log` and returns a controlled failed result. Setup, publish and report errors end the run with exit 1.
4. **Re-extraction failure** (`pipeline.py`): the valid first extraction is kept and flagged `provider_mismatch` (exit 2).
5. **Expected bills**: taken from both templates; a missing result, no results or no bills exits 1.
6. **Required rows**: 10 and 120 are enforced independently of the template counts (`Templates.check_shape`, `verify_files`).
7. **Verification** counts question IDs, so an unknown ID is reported, not raised.
8. **Q8**: a month without a usable history row reads "there is no usable history row for ...".

SPEC §12, §13.2, §13.4, §14 and the change log were updated.

## Tests

New regression tests in `tests/test_batch_regressions.py` and `tests/test_answers.py`. Results: pytest 802 passed, Ruff and mypy clean at the time of writing; strict trajectory check and `git diff --check` as reported in the session.

## Limits

- The two renames are not atomic against a hard kill between them; a leftover single file is possible in that narrow case.
- Earlier pairs are kept as `*.stale`, not deleted.
- Not run on real bills or the real model. UI, `evaluate.py`, free-form answers and README run steps are not built. Level 2 wording is not compared with organizer reference answers.
