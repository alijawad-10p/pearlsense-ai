# Prompt: stage 09f, review page usability and layout (verbatim)

# Stage 09f: Review page usability and layout

Save this prompt verbatim to `source/trajectory/coding-agent/stage-09f/prompt.md` and add its INDEX.md row (status: sanitized-pending-review) before starting.

The "Review the masked preview" page must be usable by a non-technical person and visually consistent with the design handoff. Fix the following. Take before/after headless-Chrome screenshots at 1440 and 390 px using the synthetic bill only, and look at the after shots yourself before reporting.

## 1. Progress stepper (shared component, used wherever the pipeline steps appear)
- Six equal columns (CSS grid `repeat(6, minmax(0, 1fr))`), spanning exactly the content width and aligned to its left edge.
- Each step: a 28px numbered circle, the label (14px 600) under it, and the status (12px) under the label. A 2px connector line joins the circles.
- States:
  - Done: `--ps-success` circle with a check icon instead of the number; label `--ps-text`.
  - Current: `--ps-primary` circle; label `--ps-primary` 700; status "Your turn".
  - Pending: `--ps-border-strong` outline circle; label and status `--ps-text-body`.
- The connector is `--ps-success` between completed steps, `--ps-border` elsewhere.
- No pill borders, no clipped text, no status text inside the circle row.
- At ≤ 768px, collapse to one line: "Step 3 of 6 · Review" with a thin progress bar.
- Redact's status shows the real count ("2 masked"), not just "Done".

## 2. One message, not three
- Remove the "0 regions masked" badge above the banner and the separate blue "Awaiting your review" banner.
- Keep one callout at the top of the page:
  - When regions were detected (info style): "Check the masked preview. Draw a box over anything personal that is still visible, then approve."
  - When zero were detected (warning style): "Nothing was masked automatically. Look carefully for names, account or reference numbers, meter numbers and meter photos. Draw a box over each one, then approve."
- The right panel shows the count once, in its heading: "Masked areas (N)".

## 3. Mask by drawing, not by typing coordinates
- Primary method: the user drags a rectangle on the masked preview.
  - Implement with `st.altair_chart(..., on_select="rerun")`, using an Altair `mark_image` layer of the masked preview plus an interval (brush) selection. The x/y scales map 1:1 to image pixels, with y reversed.
  - No new dependencies: Altair ships with Streamlit.
  - While a box is selected, show it outlined in `--ps-danger`, plus two buttons: "Mask this area" (primary) and "Clear selection" (secondary), and the Reason select (default "Personal detail").
  - "Mask this area" adds the region through the existing redaction code path, so the same validation, fail-closed behaviour and logging apply, then re-renders the preview.
- Helper line above the image: "Drag over anything personal to hide it."
- Each masked area is listed in the right panel as a row: reason, a small size label (e.g. "120 × 40 px") and a "Remove" button. Hovering a row (or focusing it with the keyboard) highlights that box on the preview.
- Keep coordinate entry only as a fallback, inside a collapsed expander "Enter exact coordinates (advanced)" at the bottom of the right panel. The "Show coordinate grid" checkbox moves into that expander too.
- If the Altair interval selection can't give reliable pixel coordinates in the pinned Streamlit version, stop and report before building a fallback. The fallback is a labelled grid overlay (columns A–H × rows 1–12) where the user picks cells with `st.pills` and each picked cell becomes a masked region.
- Keyboard and screen-reader users must still be able to add regions (the advanced coordinate form covers this). Say so in the helper text of the expander.

## 4. Layout grid
- Two columns at a 3 : 2 ratio with a 24px gap (`st.columns([3, 2], gap="medium", vertical_alignment="top")`). Both cards use 24px padding with no extra top margin before the card title.
- The preview image fills its card width, with its caption directly under it.
- At ≤ 768px the columns stack: preview first, then the panel.

## 5. Action bar
- One row at the bottom of the content width, separated by a 1px `--ps-border` top rule with 16px padding.
- Left: "Remove this image" as a tertiary button (text style, `--ps-danger` text, trash icon, 44px target).
- Right: exactly one primary action.
  - Before approval: "Approve masked preview".
  - After approval: the same slot becomes "Extract bill". Do not show a disabled Extract button.
- The approve button is disabled only while a box is selected but not yet masked or cleared, with the helper "Mask or clear the selected area first".
- At ≤ 768px the buttons stack full width with the primary first.

## Constraints
- Explicit approval stays mandatory, including when zero regions are detected, and nothing reaches Gemini before approval.
- Masks are solid, the original image is never displayed, and manually drawn regions go through the same redaction path and checks as reviewed regions.
- Don't change extraction, prompts, schemas, CSV contracts, the Decimal JSON writer or privacy wording elsewhere. The OCR-detection conflict with SPEC §5.4 stays as it is.
- No new dependencies; Streamlit stays pinned.
- Synthetic fixtures and fake clients in tests, including a test that a drawn region produces the same masked output as the same region entered by coordinates.
- Don't read `.env`, inspect challenge images or previews, make real model requests, stage, commit or push.

## Validation and report
Run full pytest (report the passed count from `pytest -q 2>&1 | tail -3`), `ruff check`, `ruff format --check`, strict mypy, ground-truth validation and `export_trajectory.py check`.

Report:
1. Each numbered item: fixed / not possible, and why.
2. Whether drag-to-mask works via Altair, or the grid fallback was used.
3. Screenshot paths.
4. Changed files.
5. Actual validation results.
6. Manual checks for me.
