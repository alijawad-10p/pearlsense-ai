# Prompt: stage 10d, simplify navigation and minimal errors (verbatim)

# Stage 10d: Simplify navigation + minimal errors
Save to `source/trajectory/coding-agent/stage-10d/prompt.md` + INDEX row (sanitized-pending-review).

## A. Information architecture
1. Pages: "Decode a bill" (rename Dashboard), "Results" (merge Bill details + Ask), "Batch". Remove the separate Ask page. Old URLs (/ask, /bill-details) redirect to Results. Privacy stays a hidden page with the sidebar link.
2. Decode a bill: hero, sample cards, drop zone, privacy card, then the review/approve/extract flow. Remove any result content (KPIs, charges, answers) from this page. On successful extraction, `st.switch_page` to Results.
3. Results: page header (bill + provider chip + month), the KPI row, then sticky tabs Overview · Questions · Level 1 JSON · Checks · History. The Questions tab holds the 12 pills, free-form input and answers, with the same logic as the old Ask page. With no bill loaded, show the shared empty state with "Decode a bill" and "Try a sample bill" buttons.
4. Nothing appears on more than one page except the header, the status pill and the empty-state component.

## B. Minimal errors
1. Every error callout shows only a title and one sentence. Remove the "Technical details" expander and dev hints from the UI. Keep them in the local log line.
2. Body in --ps-text-body; only the icon and title in --ps-danger.
3. Copy:
   - daily_quota: "Today's free Gemini limit is used up" / "Try again after {reset_local}. Your bill is saved."
   - rate_limit: "Too many requests" / "Try again in {n}s." (countdown on the button)
   - auth: "Gemini isn't set up correctly" / "Check the API key, then restart the app."
   - network: "Can't reach Gemini" / "Check your connection and try again."
   - all others: "Couldn't read this bill" / "Please try again."
4. On daily_quota or auth, disable the primary action and show a helper line under it ("Available after {reset_local}"). Re-enable after the reset. Same on Results (Questions) and Batch.
5. README Troubleshooting: one line per error kind with the dev detail (MODEL_NAME, GEMINI_API_KEY, log path).

## C. Batch results polish
1. Verification card: 20px padding on all sides; rows 14px vertical padding. Dividers span the full inner width (same inset left and right). Badges vertically centered, never touching the card edge.
2. Results table columns: Bill | Provider (tinted chip) | Status | Flags.
   - Status is a badge: "Read" success, "Provider mismatch" warning (replaces the Provider check column), "Failed" danger, "Not attempted" neutral.
   - Flags: a single-line warning badge "C7 · 12-month history" (several: "2 flags", with the IDs in the title tooltip); "–" muted when there are none.
   - Drop the From cache column. Show one muted line above the table instead: "10 of 10 from cache".
   - All cells vertically centered, row height uniform.
3. Downloads: two secondary buttons with a download icon, auto width, side by side, left-aligned with a 12px gap, placed in the verification card's footer.
4. Streamlit top bar: make `[data-testid="stHeader"]` transparent with no height reserved, so scrolled content isn't clipped under an empty band. Keep the sidebar toggle reachable. Adjust the sticky-tab `top` offset to match.

## Rules
No changes to extraction, answers, redaction, approval, CSV contracts or privacy wording. No new dependencies. Don't read .env, make real model calls, stage, commit or push. Update tests for the new page structure.

Run pytest (report count), ruff, ruff format --check, mypy strict, ground-truth validation and trajectory check. Screenshot Decode (empty + review), Results (each tab) and the daily-quota state at 1440 and 390 (synthetic data), check them yourself, and report the changes, any redirects that don't work, changed files and results.

---

Note: the message was sent twice with the section C text pasted first and an interrupt marker; the stage text above is the complete prompt.
