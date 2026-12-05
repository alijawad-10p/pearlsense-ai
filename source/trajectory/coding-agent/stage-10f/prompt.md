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
