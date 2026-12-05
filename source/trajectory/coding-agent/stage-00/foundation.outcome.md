# Outcome: stage 00 foundation

Written by the coding agent (Claude Code) after the fact, separately from the instructions in `prompt.md`. It is a summary, not a transcript. Results below are from commands run in this session.

## What was done
- Created the project venv at `source/.venv` with `/opt/homebrew/bin/python3.12` (Python 3.12.16) and installed the latest releases, then pinned them with `pip freeze` into `source/requirements.txt` (51 packages) and `source/requirements-dev.txt` (`-r requirements.txt` plus 10 dev-only packages).
- Key versions: streamlit 1.68.0, google-genai 3.7.0, pydantic 2.14.4, pillow 13.0.0, python-dotenv 1.2.4, altair 6.3.0, pytest 9.2.0, ruff 0.17.6, mypy 2.4.1.
- Added `source/pyproject.toml`, `source/.env.example` (as SPEC §17), `source/config.py` (the only module reading the environment, plus the typed errors), `source/interaction_log.py`, `source/export_trajectory.py` (`transcript`, `design`, `check [--strict]`).
- Added placeholder prompts `source/prompts/{extraction,schema_repair,freeform}.md` (version `-v0`, marked not yet written) and `source/prompts/CHANGELOG.md` with their hashes.
- Copied the two organizer CSV templates into `source/data/templates/` with `cp` and confirmed with `cmp` that the copies are identical. Only the headers and row counts were read (10 and 120). SHA-256 values are in `source/README.md`.
- Added `source/trajectory/README.md`, `source/README.md` (skeleton), updated the root `README.md` to a short pointer, saved `prompt.md` for this stage, and added INDEX rows.
- Added tests: `test_config.py`, `test_prompts.py`, `test_interaction_log.py`, `test_trajectory.py`, `test_repo_hygiene.py`, `test_templates.py`.
- After review, applied the fixes recorded in `setup-07-stage0-review-fixes.outcome.md` (hygiene tests over `git add -A` candidates, JSON-field-only raw-response check, export refusal on privacy findings, export notes with counts, more tests, six redundant `.gitkeep` files removed).

## Verification performed (final run after the review fixes, from `source/`)
The first run of this stage reported 97 tests and 29 formatted files. The review fixes (see `setup-07-stage0-review-fixes.outcome.md`) added tests, so the final numbers are below.
- `python -m pytest`: 116 passed, 0 failed, 0 skipped.
- `python -m ruff check .`: all checks passed.
- `python -m ruff format --check .`: 32 files already formatted (ruff counts the Markdown records as well as the Python files, so the count grows as records are added).
- `python -m mypy .`: success, no issues in 9 source files (strict).
- `python export_trajectory.py check`: exit 0 (0 errors; the stage-00 records are listed as pending warnings, 16 at the time of the final run).
- `python export_trajectory.py check --strict`: exit 1, as expected, because those records are not yet reviewed.
- `git status`: nothing staged; `source/.venv` and the caches are ignored; `.env.example` is not ignored.

## Not done
- No transcript export (`export_trajectory.py transcript`) was written to the project for this session, because the session is still in progress. A trial export into a scratch folder outside the project succeeded.
- The Gemini client is not mocked yet, so the interaction-log tests cover the writer only. The extractor tests arrive in stage 4.
- Nothing was staged, committed or pushed. No challenge image was opened and the challenge folder was not modified.
