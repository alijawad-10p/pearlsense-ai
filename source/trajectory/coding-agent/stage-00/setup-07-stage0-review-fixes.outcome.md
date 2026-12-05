# Outcome: stage 0 review fixes (task 7)

Written by the coding agent (Claude Code) after the fact, separately from the prompt in `setup-07-stage0-review-fixes.prompt.md`. It is a summary, not a transcript. Results are from commands run in this session.

## What was done
1. `tests/test_repo_hygiene.py` now inspects what `git add -A` would add (`git ls-files -z --cached --others --exclude-standard`), so it protects the first commit as well as later ones.
2. `export_trajectory.py`: the raw-response check and redaction now match the JSON field only. The sanitizer redacts the field and the rest of its line. Both exports scan their own sanitized output before writing and are refused if anything is found; after writing, the whole trajectory is checked.
3. New tests for `load_settings(env=None)` (reads `.env`, the real environment wins, a missing file names the variable, an unchanged `.env.example` is rejected), the `design` command, `--redact-list`, and the refusal path.
4. Fake secrets, paths and image strings in tests are built from pieces. A scan of the files `git add -A` would add flags only `SPEC.md` and `source/.env.example`, which hold the placeholder key line.
5. Each export now starts with an "Export notes" block listing omitted entries, replaced blocks and redactions, with counts. `source/trajectory/README.md` documents it.
6. Removed six redundant `.gitkeep` files (`prompts`, `tests`, `data/templates`, `trajectory`, `trajectory/coding-agent`, `eval`).
7. The GitHub noreply address was identified from the authenticated account and reported in the session. It is not recorded here, and Git configuration was not changed.

## Follow-up found while saving this prompt
- This prompt quotes the bare JSON key with no value after it. The first version of the check flagged any occurrence of the key, so saving the prompt verbatim failed the check. The check and the sanitizer now flag the key only when a value follows it (a string, null, a number, a boolean, an array or an object). Prose mentions and the bare key quoted in text are not findings. Six tests were added for this, which is why the final test count is higher than in the first run of this task.

## Verification performed (final run, from `source/`)
- `python -m pytest`: 116 passed, 0 failed, 0 skipped.
- `python -m ruff check .`: all checks passed.
- `python -m ruff format --check .`: 32 files already formatted (ruff counts the Markdown records as well as the Python files; it was 30 before this task's two records were added).
- `python -m mypy .`: success, no issues in 9 source files.
- `python export_trajectory.py check`: exit 0, 0 errors, 16 warnings for records not yet reviewed.
- `python export_trajectory.py check --strict`: exit 1, as expected, because those records are not reviewed.
- A trial export of this session's raw transcript into a scratch folder outside the project succeeded and passed the checks.

## Correction to an earlier count
- The earlier proposed first-commit lists said 22 and 28 files. The correct split of the 50 files at that time was 18 for the trajectory commit and 32 for the foundation commit. With this prompt and its outcome added, it is 20 and 32, 52 in total.

## Not done
- Nothing was staged, committed or pushed. No record was marked reviewed.
- No challenge image was opened and the challenge folder was not modified.
