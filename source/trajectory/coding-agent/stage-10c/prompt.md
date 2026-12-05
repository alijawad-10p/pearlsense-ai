# Prompt: stage 10c, batch results polish (verbatim)

# Stage 10c: Batch results polish
Save this prompt to `source/trajectory/coding-agent/stage-10c/prompt.md` + INDEX row (sanitized-pending-review).

Fix on the Batch results view (CSS/components only, no logic changes):
1. Verification list: one bordered card, same left edge as the rest of the content, single 1px dividers between rows, row padding 14px 20px. Each row: check icon | title + detail | status badge, all vertically centered. The badge uses the shared badge component (12px 600, 3px 10px padding, pill, success tint), with 20px right padding. No doubled borders.
2. KPI cards: use the KPI card from Bill details (icon tile, uppercase label, value 28px 800 tabular, note line). Failed uses the danger tile only when > 0, and Need review the warning tile only when > 0.
3. Flags column: when flags > 0, show a warning badge "1 flag" and make the row expandable (or add a tooltip) listing the check IDs and names. When 0, show "–" in muted text.

No new dependencies. Don't read .env, make real model calls, stage, commit or push.
Run pytest (report count), ruff, ruff format --check, mypy strict. Screenshot Batch results at 1440 and 390 (synthetic data), check them yourself, then report: fixes, screenshot paths, changed files, results.

---

Note: the pasted message also carried a browser screenshot of the Batch results page (doubled borders and a clipped "Pass" label in the verification list); it is not stored.
