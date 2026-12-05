# Stage 09e outcome: UI polish fixes

Written by the coding agent, 2026-12-06. Not reviewed. Screenshots were taken from a scratch harness with a synthetic
bill and a stubbed detector; no challenge image, preview or OCR text was inspected, and no model request was made.

## Items

1. Skeleton loaders: fixed. `skeleton()` and every placeholder bar, shimmer and pulse are removed. The dashboard shows
   four static "What you'll get" cards (34px tile, label, one line, solid border). "What will appear here" is gone from
   Bill details, Ask and Batch. Sample cards use a document icon block instead of grey bars.
2. Shared empty card: fixed. One bordered card (tile, title, line, button row, 40px padding, 12px gap) on Bill details,
   Ask and Batch. Buttons are real Streamlit buttons. Batch shows no button (see deviations).
3. Sidebar: fixed. `st.logo` with `assets/logo.svg` and `assets/logo-icon.svg`; the old brand block is removed. Active,
   hover, collapse button and footer styled as specified; the footer dot and shield share a 16px column.
4. Page header: fixed. Title and pill share one row, the subtitle sits under the title, content is left-aligned to
   the header. Below 560px the pill wraps under the title (it cannot fit beside it at 390px on the Dashboard).
5. Drop zone and privacy card: fixed. Flex column, 12px gap, 220px minimum height, icon tile, title, hint, then the
   button (relabelled "Browse files" by CSS). Surface at rest, `--ps-primary-soft` on hover and focus-within. "How
   masking works" is the last line of the privacy card. Privacy wording unchanged.
6. Batch: fixed. The temporary-folder lines are removed, two chips ("N bills found", "N reviewed") sit on one row with
   "Generate CSVs".
7. Ask: fixed. `st.pills` with a selected state; focus ring (2px primary, 3px halo) on pills and sample cards.
8. Consistency: fixed for buttons (44px, 8px, 20px padding, 15px 600; pills stay 13px chips as designed) and for
   Material icons. Badge icons are 14px.

## Deviations to review

- Batch empty card has no button, because "Generate CSVs" is the single primary action directly above it.
- Per-pill tints (blue, teal, amber groups) are not implemented.
- The footer privacy link is an `st.page_link` (it keeps the session), styled to match.
- The drop zone's text comes from CSS `::before`/`::after`; the 10 MB limit is pinned by a test across CSS and config.
- New non-handoff token `--ps-amethyst-hover` (rgba(255,255,255,0.06)) as the prompt specifies.

## Open, unchanged

The OCR-detection conflict with SPEC §5.4 is still undecided. Detection behaviour and privacy wording are unchanged.

## Validation

Full pytest, ruff check, ruff format --check, strict mypy, `ground_truth.py --validate` (5 of 5) and
`export_trajectory.py check` (0 errors) were run at the end of the session. The `output/*.csv` and `.stale` hashes are
unchanged.
