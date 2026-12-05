# Stage 10c outcome: batch results polish

Written by the coding agent, 2026-12-06. Not reviewed. Synthetic batch data only (scratch harness); no `.env` was read,
no challenge image was inspected and no model request was made.

## Items

1. Verification list: fixed. One bordered card (12px radius), one 1px divider between rows, row padding 14px 20px,
   icon | title and detail | badge, vertically centred. The state is the shared badge (success or danger); the card's
   20px padding gives the badge its right space. The queue list keeps its own rules, so nothing doubled remains.
2. KPI cards: fixed. Bills read, Need review and Failed use the Bill details card with icon tiles. Need review uses the
   warning tile and Failed the danger tile only when above 0 (blue otherwise). Cause of the small values: Streamlit's
   paragraph rules beat the single-class selectors, so the KPI and checklist selectors are now two classes deep.
3. Flags column: fixed. A warning badge "1 flag" / "N flags" in a `<details>` that opens a list of check IDs and names;
   "–" in muted text for none.

## Deviations to review

- The shared badge is now 12px 600 with 3px 10px padding everywhere (it was 700 with 4px 12px), as the prompt describes.
- Check names did not exist in the code; `ui_flow.CHECK_NAMES` holds short names written for the display (C1 to C8, N1 to N3).
- `BatchRow` gained `flag_checks` (additive, default empty); `components` gained `flags_cell`, an `Html` cell marker for
  `data_table`, and the `warning` and `danger` tile tints. No logic, CSV or extraction code changed.
- The Flags column is no longer right-aligned (it holds a badge).
- The results table still scrolls sideways at 390 px, as before.

## Screenshots (synthetic)

`/private/tmp/claude-502/s/304018901624/scratchpad/ui/shots10c/`: `batch_1440.png`, `batch_390.png`, `batch_open_1440.png`,
`batch_open_390.png`, `results_1440.png`, `results_390.png`.

## Validation

pytest 1147 passed, ruff and format clean, strict mypy clean (64 files). The OCR-detection conflict with SPEC §5.4 is
still undecided and unchanged.
