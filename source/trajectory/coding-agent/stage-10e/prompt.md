# Prompt: stage 10e, consolidated fixes, submission guard, commit plan, report (verbatim)

# Stage 10e: Consolidated fixes, submission guard, commit plan, report
Save to source/trajectory/coding-agent/stage-10e/prompt.md + INDEX row (sanitized-pending-review).
Rules: extraction, extraction prompts, redaction, approval, CSV contracts unchanged. No new deps. Don't read .env, make model calls, stage, commit or push.

A. Submission
1. MODEL_NAME allowlist: gemini-3.5-flash (default), gemini-3.5-flash-lite, gemini-3.1-flash, gemini-3.1-flash-lite; anything else fails at startup with a clear message. Covers app, batch, Q&A, eval scripts. Test it.
2. README: final model gemini-3.5-flash (replace gemini-3.8-flash); allowed list; How to run / Model / AI usage sections.
3. scripts/package_submission.py → dist/submission.zip:
   - Contents: output/ holds only level1.csv + level2.csv; source/ is git-tracked files only (no .env, logs, cache, challenge data, venv); demo/ if present.
   - Fail on: wrong headers, wrong bill IDs, row count ≠ 10/120, bad JSON or missing keys, an API-key pattern, a non-allowed model name.
   - Grep for hard-coded test answers.

B. Level 2 (deterministic; level1.csv must stay byte-identical)
4. Q4: first line "By {due}: pay PKR {payable_within}, no surcharge". Drop tiers on/before due. Surcharge = payable − payable_within (note "printed figure differs" if it does). Drop tiers with conflicting dates.
5. Q3: dedupe, drop zero lines, drop the "reference units differ" sentence when ref units are 0/null.
6. Q12: omit the components sentence when the difference is 0.
7. "it is" for one excluded month; decimals always 2 places.
8. C1 N/A when payable_within ≤ 0 or no after-due amount. Explain C4; fix it if IESCO_0003/0005 are false positives.

C. Results
9. Title "{Provider} bill · {Month Year}".
10. UI never shows a leading minus: credits read "PKR {abs} credit"; Payable KPI credit = "Nothing to pay" (success). CSV/JSON stay signed.
11. Units KPI: null + registers → "Net metering · see History"; else "Not printed".
12. Checks: plain name + plain result per row, raw text in tooltip, N/A rows in a collapsed expander.
13. Q&A: new prompt version + CHANGELOG (plain 1–3 sentences, no markdown, short glossary incl. CR = credit, flag-aware); context amounts pre-formatted; strip list markers; palette avatars; "Text only" callout → one muted caption.

D. Batch
14. Bills/templates fields read-only (disabled) with tooltip "Fixed to the challenge test set so the submission files are always built from the right bills. Use the CLI for other folders." Values persist after a run.
15. Progress list in verification-card style (padding, aligned, badges off the edge).
16. Need review = bills with any flag or mismatch, note "{n} flagged · {m} mismatched".

E. Validate and record
17. Run pytest (count), ruff, ruff format --check, mypy strict, ground-truth, trajectory check. Regenerate CSVs from cache only; level1 identical; summarize the level2 diff. Package script check-only. Screenshots at 1440 of Results (credit bill) + Batch; check them yourself.
18. Record owner decisions in the SPEC change log + README:
    - OCR detection is assistive only; review + approval remain the control; zero detections never skip review (update §5.4/§8).
    - README privacy: three steps + "Detection can miss meter numbers or photos; review exists for that."
    - §16.3: free-form questions stay in the local gitignored log.
    - Update old page names in the eval/ui checklists.

F. Commit plan (do NOT stage or commit)
19. Write source/eval/commit-plan.md:
    - Safety check: .env, challenge data, logs, cache, original images and scratch are untracked/ignored; list any that aren't.
    - Proposed commits in order (09a, 09b, 09d, 09e, 09f, 10b, 10c, 10d, 10e; combine adjacent ones if they can't be split, and say why). Each: message, exact file list, one-line purpose.
    - Files that don't fit a stage or you're unsure about.

G. Implementation report
20. Write source/eval/implementation-report.md, factual, real numbers from this run, "not measured" where none:
    1. Summary: app + pipeline in 5–8 lines.
    2. Submission readiness ✅/❌: files and headers, row counts, allowed model, README sections, no keys, no hard-coded answers, demo pending.
    3. Level 1: non-null keys per bill (/18), check results per bill, known extraction weaknesses.
    4. Level 2: one line per Q1–Q12 on how it's computed, the D1–D6 decisions, this stage's level2 diff.
    5. Privacy: masking, approval, OCR decision, what is logged where, what never leaves the machine.
    6. AI engineering: model, prompts and versions, schema validation and repair, retries and call budget, cache, error handling.
    7. UI: pages and main flows.
    8. Testing: test count, lint/type, ground truth, open manual checks.
    9. Limitations and risks, ranked by score impact.
    10. Remaining steps before submission, in order.

Report in chat: per-item status, C4 finding, level2 diff summary, package check output, screenshot paths, validation results, paths of commit-plan.md and implementation-report.md.

## Messages before this prompt (model switch; backfilled)

Backfilled 2026-12-06 from the session's own record of the owner's messages; no per-message timestamps are available. The first two came with screenshots (the daily-limit lock and the AI Studio rate-limit page), which are not included. Order as received; the exact interleaving with the assistant's replies is not recorded.

### Message 1

~~~~text
for testing I am getting this maybe temporary we can change the model to test and see if it is working
~~~~

### Message 2

~~~~text
please switch and rerun so I can test
~~~~

### Message 3

~~~~text
no I dont want you to run extraction i wanna test it from UI only by switching
~~~~

### Message 4

~~~~text
lets go with Gemini 3.5 Flash Lite
~~~~

### Message 5

~~~~text
we used Gemini 3.8 Flash but now I wanna switch to Gemini 3.5 Flash Lite
~~~~
