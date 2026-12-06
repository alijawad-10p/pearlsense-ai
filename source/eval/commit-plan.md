# Commit plan (nothing is staged or committed)

Reconciled 2026-12-06 against `git status --short -uall` (71 paths: 36 new, 33 modified, 2 deleted by the move of SPEC.md and IMPLEMENTATION_PROMPT.md). Every path appears in exactly one commit below. Last commit: `8b24969 feat: add Streamlit UI foundation and app shell (stage 9a)`, so 09a is already committed.

## 1. Safety check

Ignored and not tracked: `source/.env`, `Challenge - 001/`, `source/data/challenge/`, `source/logs/`, `source/.cache/`, `source/.masked/`, `demo/raw/`, `source/.venv/`, caches. `/dist/` and `*.stale` are now ignored (`.gitignore`, commit 4); the two `output/*.stale` files were deleted. No image, screenshot, preview, cache, log, zip or secret appears in the status list (checked by extension and name). Scratch screenshots and the replay harness live outside the repository.

## 2. Why stages are not split

`app.py`, `components.py`, `ui_flow.py`, `theme.py`, `assets/styles.css` and their tests were rewritten in each of stages 09b to 10f and only the final text exists, so they are one commit (2). `ui_flow.py`, `errors.py` and several tests are new files.

## 3. Order and dependencies

1, then 2 (needs 1), then 3 (its `--check` passes only after 1 and 4), 4, 5 in any order after 1. Commits 4 and 5 touch only documentation. After commit 4, SPEC.md and IMPLEMENTATION_PROMPT.md live in `source/docs/`; the root keeps README.md, output/, scripts/, demo/ and source/.

## 4. Commits

### Commit 1

Message: `feat: typed model errors, model allowlist (default gemini-3.5-flash-lite), Level 2 wording fixes and freeform-v2 prompt`

Purpose: Back end only: typed model errors and quota handling (10d), the MODEL_NAME allowlist (10e, 10f), Q2/Q3/Q4/Q12 wording and PKR-only 2-decimal formatting, check C1 rule, plain Q&A prompt.

Files:

- `source/.env.example` (M)
- `source/answers.py` (M)
- `source/checks.py` (M)
- `source/config.py` (M)
- `source/errors.py` (?? (new))
- `source/evaluate.py` (M)
- `source/extractor.py` (M)
- `source/gemini_client.py` (M)
- `source/pipeline.py` (M)
- `source/prompts/CHANGELOG.md` (M)
- `source/prompts/freeform.md` (M)
- `source/tests/test_answers.py` (M)
- `source/tests/test_checks.py` (M)
- `source/tests/test_config.py` (M)
- `source/tests/test_errors.py` (?? (new))
- `source/tests/test_extraction_prompt.py` (M)
- `source/tests/test_freeform.py` (M)

### Commit 2

Message: `feat: Decode, Results and Batch pages on the 10Pearls design system`

Purpose: The whole UI (stages 09b, 09d, 09e, 09f, 10b, 10c, 10d, 10e, 10f combined) and its tests. Needs commit 1 (errors.py, config.ALLOWED_MODELS).

Files:

- `source/.streamlit/config.toml` (M)
- `source/app.py` (M)
- `source/assets/logo-icon.svg` (?? (new))
- `source/assets/logo.svg` (?? (new))
- `source/assets/styles.css` (M)
- `source/components.py` (M)
- `source/tests/test_app_pages.py` (?? (new))
- `source/tests/test_app_shell.py` (M)
- `source/tests/test_components.py` (M)
- `source/tests/test_theme.py` (M)
- `source/tests/test_ui_flow.py` (?? (new))
- `source/theme.py` (M)
- `source/ui_flow.py` (?? (new))

### Commit 3

Message: `feat: add submission packaging script with output, secret and model checks`

Purpose: source/scripts/package_submission.py and its tests. Its --check reads config.py, .env.example and the README, so it passes only after commits 1 and 4.

Files:

- `source/scripts/package_submission.py` (?? (new))
- `source/tests/test_package_submission.py` (?? (new))

### Commit 4

Message: `docs: move SPEC and implementation prompt to source/docs, README, change log, design handoff, checklists`

Purpose: Docs only: SPEC and IMPLEMENTATION_PROMPT moved to source/docs/ (old root paths deleted), README rewrite, SPEC change log, design handoff reference, UI checklists, commit plan and implementation report, .gitignore (/dist/, *.stale), repo hygiene test path update.

Files:

- `.gitignore` (M)
- `IMPLEMENTATION_PROMPT.md` (D)
- `SPEC.md` (D)
- `source/README.md` (M)
- `source/docs/IMPLEMENTATION_PROMPT.md` (?? (new))
- `source/docs/SPEC.md` (?? (new))
- `source/eval/commit-plan.md` (?? (new))
- `source/eval/implementation-report.md` (?? (new))
- `source/eval/reports/README.md` (?? (new))
- `source/eval/ui/README.md` (M)
- `source/eval/ui/brand-reference.md` (M)
- `source/eval/ui/design-handoff/README.md` (?? (new))
- `source/eval/ui/design-handoff/screens/Ask.dc.html` (?? (new))
- `source/eval/ui/design-handoff/screens/Batch.dc.html` (?? (new))
- `source/eval/ui/design-handoff/screens/BillDetails.dc.html` (?? (new))
- `source/eval/ui/design-handoff/screens/Guide.dc.html` (?? (new))
- `source/eval/ui/design-handoff/screens/Main.dc.html` (?? (new))
- `source/eval/ui/design-handoff/screens/Sidebar.dc.html` (?? (new))
- `source/eval/ui/design-handoff/tokens.css` (?? (new))
- `source/tests/test_repo_hygiene.py` (M)

### Commit 5

Message: `docs: record coding-agent prompts and outcomes for stages 09b to 10f`

Purpose: Trajectory records, sanitized, pending owner review. Run python export_trajectory.py check first.

Files:

- `source/trajectory/INDEX.md` (M)
- `source/trajectory/coding-agent/stage-09d/outcome.md` (?? (new))
- `source/trajectory/coding-agent/stage-09d/prompt.md` (?? (new))
- `source/trajectory/coding-agent/stage-09e/outcome.md` (?? (new))
- `source/trajectory/coding-agent/stage-09e/prompt.md` (?? (new))
- `source/trajectory/coding-agent/stage-09f/outcome.md` (?? (new))
- `source/trajectory/coding-agent/stage-09f/prompt.md` (?? (new))
- `source/trajectory/coding-agent/stage-10b/outcome.md` (?? (new))
- `source/trajectory/coding-agent/stage-10b/prompt.md` (?? (new))
- `source/trajectory/coding-agent/stage-10c/outcome.md` (?? (new))
- `source/trajectory/coding-agent/stage-10c/prompt.md` (?? (new))
- `source/trajectory/coding-agent/stage-10d/outcome.md` (?? (new))
- `source/trajectory/coding-agent/stage-10d/prompt.md` (?? (new))
- `source/trajectory/coding-agent/stage-10e/outcome.md` (?? (new))
- `source/trajectory/coding-agent/stage-10e/prompt.md` (?? (new))
- `source/trajectory/coding-agent/stage-10f/outcome.md` (?? (new))
- `source/trajectory/coding-agent/stage-10f/prompt.md` (?? (new))
- `source/trajectory/coding-agent/stage-18/outcome.md` (M)
- `source/trajectory/coding-agent/stage-18/prompt.md` (M)

## 5. Reconciliation table

| path | status | planned commit |
|---|---|---|
| `.gitignore` | M | 4 |
| `IMPLEMENTATION_PROMPT.md` | D | 4 |
| `SPEC.md` | D | 4 |
| `source/scripts/package_submission.py` | ?? (new) | 3 |
| `source/.env.example` | M | 1 |
| `source/.streamlit/config.toml` | M | 2 |
| `source/README.md` | M | 4 |
| `source/answers.py` | M | 1 |
| `source/app.py` | M | 2 |
| `source/assets/logo-icon.svg` | ?? (new) | 2 |
| `source/assets/logo.svg` | ?? (new) | 2 |
| `source/assets/styles.css` | M | 2 |
| `source/checks.py` | M | 1 |
| `source/components.py` | M | 2 |
| `source/config.py` | M | 1 |
| `source/docs/IMPLEMENTATION_PROMPT.md` | ?? (new) | 4 |
| `source/docs/SPEC.md` | ?? (new) | 4 |
| `source/errors.py` | ?? (new) | 1 |
| `source/eval/commit-plan.md` | ?? (new) | 4 |
| `source/eval/implementation-report.md` | ?? (new) | 4 |
| `source/eval/reports/README.md` | ?? (new) | 4 |
| `source/eval/ui/README.md` | M | 4 |
| `source/eval/ui/brand-reference.md` | M | 4 |
| `source/eval/ui/design-handoff/README.md` | ?? (new) | 4 |
| `source/eval/ui/design-handoff/screens/Ask.dc.html` | ?? (new) | 4 |
| `source/eval/ui/design-handoff/screens/Batch.dc.html` | ?? (new) | 4 |
| `source/eval/ui/design-handoff/screens/BillDetails.dc.html` | ?? (new) | 4 |
| `source/eval/ui/design-handoff/screens/Guide.dc.html` | ?? (new) | 4 |
| `source/eval/ui/design-handoff/screens/Main.dc.html` | ?? (new) | 4 |
| `source/eval/ui/design-handoff/screens/Sidebar.dc.html` | ?? (new) | 4 |
| `source/eval/ui/design-handoff/tokens.css` | ?? (new) | 4 |
| `source/evaluate.py` | M | 1 |
| `source/extractor.py` | M | 1 |
| `source/gemini_client.py` | M | 1 |
| `source/pipeline.py` | M | 1 |
| `source/prompts/CHANGELOG.md` | M | 1 |
| `source/prompts/freeform.md` | M | 1 |
| `source/tests/test_answers.py` | M | 1 |
| `source/tests/test_app_pages.py` | ?? (new) | 2 |
| `source/tests/test_app_shell.py` | M | 2 |
| `source/tests/test_checks.py` | M | 1 |
| `source/tests/test_components.py` | M | 2 |
| `source/tests/test_config.py` | M | 1 |
| `source/tests/test_errors.py` | ?? (new) | 1 |
| `source/tests/test_extraction_prompt.py` | M | 1 |
| `source/tests/test_freeform.py` | M | 1 |
| `source/tests/test_package_submission.py` | ?? (new) | 3 |
| `source/tests/test_repo_hygiene.py` | M | 4 |
| `source/tests/test_theme.py` | M | 2 |
| `source/tests/test_ui_flow.py` | ?? (new) | 2 |
| `source/theme.py` | M | 2 |
| `source/trajectory/INDEX.md` | M | 5 |
| `source/trajectory/coding-agent/stage-09d/outcome.md` | ?? (new) | 5 |
| `source/trajectory/coding-agent/stage-09d/prompt.md` | ?? (new) | 5 |
| `source/trajectory/coding-agent/stage-09e/outcome.md` | ?? (new) | 5 |
| `source/trajectory/coding-agent/stage-09e/prompt.md` | ?? (new) | 5 |
| `source/trajectory/coding-agent/stage-09f/outcome.md` | ?? (new) | 5 |
| `source/trajectory/coding-agent/stage-09f/prompt.md` | ?? (new) | 5 |
| `source/trajectory/coding-agent/stage-10b/outcome.md` | ?? (new) | 5 |
| `source/trajectory/coding-agent/stage-10b/prompt.md` | ?? (new) | 5 |
| `source/trajectory/coding-agent/stage-10c/outcome.md` | ?? (new) | 5 |
| `source/trajectory/coding-agent/stage-10c/prompt.md` | ?? (new) | 5 |
| `source/trajectory/coding-agent/stage-10d/outcome.md` | ?? (new) | 5 |
| `source/trajectory/coding-agent/stage-10d/prompt.md` | ?? (new) | 5 |
| `source/trajectory/coding-agent/stage-10e/outcome.md` | ?? (new) | 5 |
| `source/trajectory/coding-agent/stage-10e/prompt.md` | ?? (new) | 5 |
| `source/trajectory/coding-agent/stage-10f/outcome.md` | ?? (new) | 5 |
| `source/trajectory/coding-agent/stage-10f/prompt.md` | ?? (new) | 5 |
| `source/trajectory/coding-agent/stage-18/outcome.md` | M | 5 |
| `source/trajectory/coding-agent/stage-18/prompt.md` | M | 5 |
| `source/ui_flow.py` | ?? (new) | 2 |

## 6. Unaccounted files

None: every one of the 71 paths is in the table. Nothing is marked "not in plan".

## 7. Held back (not changed, not in any commit)

- `output/level1.csv`, `output/level2.csv`: tracked and unchanged; they come from an earlier run by a non-submitted model. Do not commit new versions until the final real run with `gemini-3.5-flash-lite`.
- `source/eval/ui/design-handoff/` is reference material (commit 4); leave it out if you want a smaller repository (nothing imports it).
