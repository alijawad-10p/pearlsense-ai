# Stage 10b outcome: clear, actionable error states

Written by the coding agent, 2026-12-06. Not reviewed. Fake clients and a synthetic bill only; no `.env` was read by the
agent, no challenge image was inspected and no real model request was made.

## Items

1. Icons: fixed. The cause was `st.status` showing an error icon in the system font ("rror"). The progress box is now
   removed on failure, and the font rule also excludes `[data-testid^="stExpanderIcon"]`, `[class*="material-symbols"]`
   and `[translate="no"]` (Streamlit marks every icon that way). A Chrome scan of all five pages at 1440 and 390 in
   three states found no icon name rendered as text. A test pins the exclusions.
2. One error, in the right place: fixed. The status line is gone. The one callout is full width above the action bar
   (a `run-slot` container), the Extract step reads "Stopped" with an x icon, and the preview, regions and approval stay.
3. Catalogue: `errors.py`, every mapping tested end to end through the real client with fake SDK errors.
4. Model setting: see deviations; the pill shows the model, which is already in the cache key and every log line.

## Deviations to review

- The model variable in this code base is `MODEL_NAME`, not `GEMINI_MODEL`, so messages and the README say
  `MODEL_NAME`. Renaming it would silently break an existing `.env`, which the agent may not read.
- A batch now stops at a daily-quota or invalid-key failure: the remaining bills become "not attempted" failed rows
  instead of each calling Gemini again. CSV logic is unchanged (they were failed rows before too).
- `ModelError` gained `kind`, `retry_after` and `note`; `BillResult` gained `error_kind`. Both are additive.
- The reset time is shown as text; the per-minute countdown is a Streamlit fragment that reruns the page when it ends.
- The pill's model comes from the app's own settings loader; it is empty in tests and in the scratch harness.
- `pytest -q` prints no summary because `addopts` already holds `-q`; the count comes from plain `pytest`.

## Unchanged

Extraction, prompts, schemas, CSV contracts, the Decimal writer, redaction, explicit approval and privacy wording. The
OCR-detection conflict with SPEC §5.4 remains undecided.
