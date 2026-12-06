# Stage 10f prompt (verbatim)

~~~~text
# Stage 10f: Small fixes
Save this prompt verbatim to source/trajectory/coding-agent/stage-10f/prompt.md and add its INDEX row (unreviewed).

1. Q4: if |computed − printed surcharge| < 1, use the printed figure and add no "differs" note.
2. Formatting: the 2-decimal rule applies to PKR amounts only; units and percentages keep 1 decimal.
3. .gitignore: add /dist/ and *.stale; delete the two .stale files in output/.
4. Privacy card (owner-approved wording, Ali 2026-12-06; update the README privacy text to match):
   - Summary: "**Private by design.** Your bill is masked on this computer, and you approve the masked preview before anything is sent."
   - Expander "Privacy and detection limits", collapsed by default, 3 bullets:
     • Detection runs on this computer and can miss things such as handwriting, stamps or meter photos. Check the preview and draw over anything missed.
     • Only the approved masked image is sent to the Gemini API free tier, where Google may use submitted content to improve its products and human reviewers may read it.
     • If detection is unavailable, the image is blocked and never sent.
   - "How masking works →" as the card's last line, aligned with the text, 12px above it.
   - Card top-aligned with the drop zone; no forced height.
5. commit-plan.md: add this stage's files to the plan.

Rules:
- Do not run tests, lint, formatting, type checks or other verification commands; I'll run them myself.
- No Gemini requests. Don't access challenge images or previews, read or print secrets, or stage/commit/push.
- Replay from cache only and confirm level1.csv stays byte-identical.
- Report what changed and any unresolved issues in under 10 lines.
~~~~

## Follow-up 1 (verbatim)

~~~~text
Stage 10f follow-up 1 (append this verbatim to stage-10f/prompt.md):

1. Model selection audit (code only, no API requests):
   - Final default MODEL_NAME is gemini-3.5-flash-lite. .env may select any allowed model (gemini-3.5-flash, gemini-3.5-flash-lite, gemini-3.1-flash, gemini-3.1-flash-lite); anything else fails at startup.
   - README, implementation-report.md and the package check name gemini-3.5-flash-lite as the final model.
   - The active model is never silent: shown in the status pill, printed at app/CLI startup, recorded in every log line and in the batch summary.
   - Remove every code path and string that can select gemini-3.8-flash, including baseline replay. Keep baseline results only as a static file in source/eval/, noted as from an earlier, non-submitted model.
   - Confirm app, batch, Q&A and evaluation share one config path.
2. Results page privacy strip: one line matching the card summary: "Private by design. Your bill is masked on this computer, and you approve the masked preview before anything is sent."
3. Update test_answers.py expectations to the new rule (PKR 2 decimals; units and percentages 1 decimal). Change expectations only, not logic.
4. Review commit-plan.md against the full working tree (10e, 10f, these follow-ups): every intended file in exactly one logical commit, order and dependencies clear; exclude generated files, secrets, challenge images, previews, cache, logs, dist and stale outputs. List any unaccounted file.
5. Record all of this in the stage-10f outcome.

Rules: no tests/lint/type checks except `pytest tests/test_answers.py -q 2>&1 | tail -1`. No Gemini requests, no challenge images/previews, no secrets, no staging/commits/pushes.
Report (under 15 lines): changed files, confirmed model behaviour, proposed commit groups, unaccounted files, anything unresolved.
~~~~

## Later messages (backfill)

Backfilled 2026-12-06. The session does not expose per-message timestamps, so none are recorded; messages are in chronological order. Text is verbatim as received.

The stage 10f specification and follow-up 1 are saved above. Not available in the session context (listed as missing): the 'Implement Stage 10f' message's attached specification (the first attempt had none), and any message sent from outside this session.

### Message A (first 10f request; the specification did not come through, so nothing was implemented)

~~~~text
Implement Stage 10f exactly as specified above.

Do not run tests, lint, formatting, type checks, validation suites or any other verification commands. Do not make Gemini requests or commits.

Make the Q4, formatting, `.gitignore`, stale-file cleanup, privacy-card, README and commit-plan changes. Save this prompt verbatim to `source/trajectory/coding-agent/stage-10f/prompt.md` and add the INDEX row, leaving it unreviewed.

Also complete the model ID and configuration checks described above, without making API requests.

Replay from cache only and confirm `level1.csv` remains byte-identical. Do not access challenge images or previews, read or print secrets, or stage/commit/push.

Report what changed and any unresolved issues in fewer than 10 lines. Do not spend tokens on test execution or lengthy explanations.
~~~~

### Message B (fixes after follow-up 1)

~~~~text
Local results: 1 failing test and 2 ruff E501 errors. Fix only these:
1. tests/test_components.py::test_the_sample_card_and_privacy_card_use_the_design_copy fails. Check components.py ~line 706: if PRIVACY_CARD_SUMMARY already includes "Private by design.", the card shows it twice; fix the rendering so it appears once, bold. Update the test only if the code is right and the expectation is stale.
2. E501 at app.py:1197 and components.py:706: wrap the lines (no ignore comments).
3. Confirm check_final_model scans only code/config (.py, .toml, .env.example), not docs or trajectory; narrow it if needed and show the patterns.
Run only: `python -m pytest tests/test_components.py -q 2>&1 | tail -1` and `python -m ruff check app.py components.py`. No Gemini requests, no commits. Report in under 6 lines.
~~~~

### Message C

~~~~text
Widen the non-allowed model scan in check_final_model: apply `gemini-\d[\w.\-]*` to every packaged .py, .toml and .env.example file, excluding only source/tests/, source/trajectory/, source/eval/ and *.md. Any match not in the allowlist fails. Then run only `python -m pytest tests/test_package_submission.py -q 2>&1 | tail -1`. Report in under 4 lines. No commits.
~~~~

### Message D

~~~~text
One failing test: tests/test_app_shell.py::test_the_privacy_page_is_one_help_destination_with_the_full_notice.
The privacy page must keep the full notice (all three bullets incl. the Google free-tier disclosure); only the card/strip are short. If the follow-up removed the full notice from the privacy page, restore it (code fix). If the page is right and the test is stale, update the test. Tell me which.
Also give me the exact mypy command you use.
Run only that test file. Report in under 4 lines. No commits.
~~~~

### Message E

~~~~text
Two remaining issues:
1. mypy: answers.py:315 passes `Decimal | None` to pkr(). Handle None properly (the answer should say the value isn't printed, not crash). No `type: ignore`. Add a test for the None case.
2. tests/test_app_pages.py::test_the_privacy_page_and_the_dashboard_say_the_same_privacy_statement fails. Both must show the identical summary line once; the privacy page then adds the three bullets and the full notice. Fix the code if the summary differs or repeats; update the test only if it's stale. Tell me which.
Run only: those two test files and `python -m mypy answers.py`. Report in under 4 lines. No commits.
~~~~

### Message F (reconcile)

~~~~text
`git status` shows 67 untracked/changed files, but the commit plan and --check covered fewer. Before committing anything:
1. Run `git status --short -uall` and reconcile every path against commit-plan.md.
2. Show me a table: path · status (??/M/D) · planned commit, or "not in plan" with a reason.
3. Flag anything unexpected (generated files, screenshots, caches, images, previews, secrets) that should be ignored, not committed.
4. Update commit-plan.md so every intended file is in exactly one commit.
Also apply the two approved changes: move SPEC.md (and IMPLEMENTATION_PROMPT.md if at root) into source/docs/ with references updated (commit 4), and remove the ".gitignore itself is unchanged" line.
Do not stage or commit yet. No Gemini requests. Report the table plus anything flagged.
~~~~

### Message G (approval and commits)

~~~~text
Approved. Before committing:
1. Update the second project-tree block in source/docs/SPEC.md to the current layout.
2. Change commit 5's message to "docs: record coding-agent prompts and outcomes for stages 09b to 10f".
3. Run only `python -m pytest tests/test_repo_hygiene.py -q 2>&1 | tail -1` (from source/); fix if it fails.
4. Run `python export_trajectory.py check`.
Then make the 5 commits as planned (no push), staging the SPEC/prompt move so it shows as renames.
After: `git status --short` and `python scripts/package_submission.py --check` from the repo root.
Report: 5 hashes + messages, git status, --check result. Under 10 lines. No Gemini requests.
~~~~

### Message H (Upload label)

~~~~text
Stepper label (UI text only; internal stage name unchanged): Decode → Upload. Update the 390px "Step N of 6 · {label}" line and affected tests.
~~~~

### Message I (commit; first attempt rejected by the user)

~~~~text
Commit this as `fix(ui): show "Upload" as the first stepper step`. Record it as stage 10f follow-up 2 in stage-10f/outcome.md (amend nothing). No push, no Gemini requests. Report the hash.
~~~~

### Message J (reason given when the first commit command was rejected)

~~~~text
one liner commit message
~~~~

### Message K (this backfill request)

~~~~text
Trajectory backfill (no Gemini requests):
1. Append to the relevant stage prompt.md files, verbatim with timestamps, every prompt I've sent since stage 10e that isn't saved yet (follow-ups, test fixes, the reconcile and commit messages, the Upload label). Don't paraphrase; if one isn't in your context, list it as missing.
2. Create source/trajectory/design/architect-chat-summary.md: the decisions made in my planning chat with Claude (architecture, privacy model, D1–D6, model choice, design-system choice, IA simplification, error UX, packaging), each with the alternative considered and the reason. Mark it "summary written by owner and coding agent; raw chat not included because it contains bill details". Leave a placeholder for my notes.
3. Add INDEX rows (unreviewed). Run `python export_trajectory.py check`.
4. Commit as `docs: backfill trajectory prompts and design summary`. No push.
Report in under 8 lines, including any missing prompts.
~~~~
