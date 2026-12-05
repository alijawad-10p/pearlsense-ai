# Stage 09f outcome: review page usability and layout

Written by the coding agent, 2026-12-06. Not reviewed. Screenshots and the drag test used the scratch harness with a
synthetic bill only; no challenge image, preview or OCR text was inspected and no model request was made.

## Drag-to-mask: works via Altair

`st.altair_chart(..., on_select="rerun")` with a `mark_image` layer and an interval selection named `brush` returns the
dragged rectangle in data units. With the x and y scales set to the image's pixel domain (y reversed) the numbers are
image pixels. Headless Chrome drags at 1000 px and 390 px wide returned exactly the dragged pixels, so the grid
fallback was not built. The chart fills its container, so a per-image CSS rule (from `theme.canvas_aspect`) sizes the
container to the image's shape; Vega keeps 6 px of width and 26 px of height for itself, which the rule allows for.

## Items

1. Stepper: fixed. Six-column grid, 28px circles, 2px connectors (green only between two completed steps), check icon
   on done steps, "Your turn" on Review, Redact shows "N masked". At 768 px or less it collapses to "Step N of 6 · Name"
   with a `progress` bar.
2. One message: fixed. One callout (info when regions were found, warning when none, success after approval). The count
   shows once, in "Masked areas (N)".
3. Draw to mask: fixed. Drag, then reason (default "Personal detail", which is the existing `other` reason),
   "Mask this area" and "Clear selection". Masking goes through `ui_flow.add_region`, the same code as typed
   coordinates. Rows show reason, size and Remove; hover or focus on a row outlines its box (first 16 rows, CSS only).
   Coordinates and the grid checkbox live in "Enter exact coordinates (advanced)", whose text names the keyboard and
   screen-reader use.
4. Grid: fixed. `st.columns([3, 2], gap="medium", vertical_alignment="top")`, no top margin before the card titles,
   caption directly under the image, columns stack at 768 px or less (preview first).
5. Action bar: fixed. Top rule and 16px padding; "Remove this image" tertiary in danger colour with a trash icon on
   the left; one primary on the right ("Approve masked preview", then "Extract bill" in the same slot, no disabled
   Extract). Approve is disabled only while a box is selected, with the helper. At 768 px or less the buttons stack
   full width, primary first.

## Deviations to review

- `DETECTION_SHORT` is no longer shown on the review card; the callout carries the same warning.
- At 390 px a masked-area row stacks its Remove button under the text (Streamlit's small-screen layout).
- Row highlighting covers areas 1 to 16.
- The chart is rendered by Vega, so a canvas shows a 3 px border of the card background around the image.
- The preview is downscaled to 1100 px wide for the chart only; coordinates stay in full-image pixels.
- `pytest -q` prints no summary here because `addopts` already contains `-q`; the count comes from plain `pytest`.

## Unchanged

Explicit approval (including zero regions), the redaction path, extraction, prompts, schemas, CSV contracts, the Decimal
writer and privacy wording elsewhere. The OCR-detection conflict with SPEC §5.4 remains undecided.
