# Outcome: SPEC and implementation-prompt update (task 6)

Written by the coding agent (Claude Code) after the fact, separately from the prompt in `setup-06-docs-update.prompt.md`. It is a summary, not a transcript.

## What was done
- Edited `SPEC.md` (now version 1.2), `IMPLEMENTATION_PROMPT.md` and `.gitignore` to apply the nine decisions in the prompt.
- `SPEC.md`:
  - 3 (privacy): no agent inspects challenge images; new item 10 discloses the earlier planning-time inspection; new item 11 states the upload limitation.
  - 16.2, 16.4, 16.5, 16.6 and 18.2 (trajectory): normal `check` warns on pending records and fails on structural and privacy problems; `check --strict` also fails on unreviewed records.
  - 18.3: prompt-freeze policy; Ali drafts ground truth by hand.
  - 21.1 to 21.3: decisions 22 to 26; A1, A2, A4, A6 and A7 approved; A3 provisional; O2 default.
  - 15.3, 15.4, 15.6 and 15.9.3: four sidebar destinations, upload limitation wording, reduced screenshot set.
  - 2.5, 19 and 20: push gate, `main` branch, cut order.
  - Change log: a v1.2 row.
- `IMPLEMENTATION_PROMPT.md`: the no-viewing rule; stages 0, 1a, 3, 4, 5, 8, 9b and 11 updated; the push hard stop; the priority order; pushing added to the ask-first list.
- `.gitignore`: added `venv/` and `/demo/raw/`.

## Verification performed
- A dry run confirmed every edit target matched exactly once in the two documents before anything was written.
- `git check-ignore` confirmed `demo/raw/`, `venv/`, `.venv/`, the challenge folder and nested Streamlit secrets are ignored, and `demo/demo.mp4`, `demo/.gitkeep`, `SPEC.md` and `output/level1.csv` are still trackable.
- A search for the old phrasing found no stale text.
- The edited documents were not re-read end to end.

## Not done
- Nothing was staged or committed. No challenge image was opened. No application code was changed and no dependencies were installed.
- The earlier records in this directory were not modified.
- Open items: A3 (provisional until the training evaluation); O2 (Ali asks the organizers once); mask drawing and training ground truth (Ali, manual).

## Later correction
- After this task, at Ali's request, `SPEC.md` 3 item 10 was reworded and a change-log row added. The wording this task first wrote said the exact set of inspected images was recorded in the planning-conversation export. That was not verified and was removed. The correction is recorded in the next task's prompt, not in this file's original text.
