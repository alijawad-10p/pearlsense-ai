# Outcome: .gitignore simplification and prompt history (task 2)

Written by the coding agent (Claude Code) after the fact, separately from the prompt in `setup-02-gitignore-simplification.prompt.md`. It is a summary, not a transcript.

## What was done
- Replaced `.gitignore` with the minimal version supplied in the prompt, character for character.
- Saved the task 1 prompt and the task 2 prompt verbatim as separate files in this directory, along with these two outcome files. Each prompt is inside a `~~~~` fence so that its own code fences stay intact.
- The task 1 prompt was available in the current session context, so it was copied exactly and not reconstructed.

## Verification performed
The method was `git check-ignore` against a throwaway bare repo outside the project, with `--work-tree` pointing at the project. No `.git` exists in the project (confirmed), so these are simulated results.

- **Ignored (checked, confirmed):**
  - `Challenge - 001/` and the files inside it
  - `source/data/challenge/`, `source/.masked/`
  - `.env`, `source/.env`, `source/a/b/.env`, `source/.env.local`
  - `__pycache__` at the source root and under `tests/`
  - `.pytest_cache`, `.venv`
  - `source/logs/` (including `llm_calls.jsonl` and `dev_raw`)
  - `source/.cache/`, `*.log`, `.DS_Store`
- **Trackable (checked, confirmed):**
  - `.env.example` and `source/.env.example`
  - `SPEC.md`, `IMPLEMENTATION_PROMPT.md`, `README.md`, `.gitignore`
  - `source/app.py`, `source/tests/test_x.py`, test fixture images
  - `output/level1.csv`, `output/level2.csv`
  - `source/trajectory/INDEX.md`, `source/trajectory/api/calls.jsonl`
  - the four prompt and outcome files in this directory
  - `source/.streamlit/config.toml`

## Gaps found in the supplied .gitignore (not changed, per instruction)
- `.streamlit/secrets.toml` contains a slash, so Git anchors it to the repository root. `source/.streamlit/secrets.toml` was checked and is NOT ignored. Streamlit reads secrets from `.streamlit/` in the app's working directory, which per SPEC is `source/`.
- `.mypy_cache/` and `.ruff_cache/` are no longer ignored.

## Not done
- Nothing was staged or committed, and Git was not initialized.
- No structure or application files were changed, and `SPEC.md`, `IMPLEMENTATION_PROMPT.md` and `Challenge - 001/` were not touched.
- These records are not listed in `source/trajectory/INDEX.md` and are not marked `reviewed`.
