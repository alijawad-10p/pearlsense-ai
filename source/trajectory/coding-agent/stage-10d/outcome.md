# Stage 10d outcome: simplify navigation, minimal errors, batch results polish

Written by the coding agent, 2026-12-06. Not reviewed. Synthetic data and fake clients only; no `.env` was read, no
challenge image was inspected and no model request was made.

## A. Information architecture

- Pages are now Decode a bill, Results and Batch (Privacy stays hidden, linked from the sidebar footer). `Dashboard`,
  `Bill details` and `Ask` are gone as pages.
- `/ask` and `/bill-details` are hidden pages that switch to Results. Checked in headless Chrome: both end at `/results`.
- Decode a bill: hero, samples, drop zone, privacy card, then the review flow. No result content. A successful
  extraction calls `st.switch_page` to Results (the "Bill decoded" toast shows there).
- Results: header (title, provider chip, month), flag and provider banners, the four KPI cards, then sticky tabs
  Overview, Questions, Level 1 JSON, Checks, History. Questions is the old Ask page unchanged in logic. With no bill:
  the shared empty state with "Decode a bill" and "Try a sample bill".
- The old Dashboard summary hero, the "Insights" cards and the duplicated Payable card were dropped so nothing repeats
  on two pages. The late-payment tiers table moved into the Overview tab.

## B. Minimal errors

- Every error callout is a title and one sentence; no "Technical details" and no dev hints. Only the icon and title are
  red. Copy is exactly as specified. Config errors use the "Gemini isn't set up correctly" copy.
- The raw detail now goes to the `pearlsense.ui` logger (and, for model calls, the existing `llm_calls.jsonl`).
- Daily limit or key error: Extract, the Questions input and pills, and Generate CSVs are disabled with a line under
  them ("Available after 1:00 PM today" / "Available after you restart the app"). The daily lock lifts at the reset time.
- README Troubleshooting: one line per kind.

## C. Batch results

- Verification card: 20px padding, 14px row padding, inset dividers, badges centred; the downloads are two secondary
  buttons with an icon, auto width, 12px gap, in the card's footer.
- Results table: Bill, Provider (tinted chip), Status badge (Read, Provider mismatch, Failed, Not attempted), Flags
  (one flag spelled out on one line, several as "N flags" with the IDs in the tooltip, a muted dash for none). A muted
  line above the table says "N of M from cache".
- The Streamlit header is transparent and fixed, so it reserves no height and nothing scrolls under a band; the sticky
  tab bar sticks at `top: 0`.

## Deviations to review

- At 768 px and below the header band gets the page colour and the content starts below it, so the logo and sidebar
  toggle stay readable and reachable. Above that it is fully transparent.
- A locking failure triggers one extra rerun so the buttons show their disabled state in the same action.
- `errors.ErrorCard` lost `todo`; `ErrorView` lost `next_step`; `components.error_state` takes a title and a sentence.
  `ErrorView` gained `reset_local`/`reset_at`; `BatchOutcome` gained `finished_at` (the lock needs the run's end time).
- The "Provider check" column and "From cache" column are gone from the batch table by request.
- Old manual-check lists in `eval/ui/README.md` still use the old page names; the 10d list is at the end.

## Validation

See the report in the conversation (pytest count, ruff, format, strict mypy, ground truth, trajectory check, hashes).
The OCR-detection conflict with SPEC §5.4 is still undecided and unchanged.
