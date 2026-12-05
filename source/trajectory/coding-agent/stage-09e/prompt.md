# Prompt: stage 09e, UI polish fixes (verbatim)

# Stage 09e: UI polish fixes

Save this prompt verbatim to `source/trajectory/coding-agent/stage-09e/prompt.md` and add its INDEX.md row (status: sanitized-pending-review) before starting.

`source/eval/ui/design-handoff/` now contains the full handoff: README.md, tokens.css and screens/*.dc.html. Read all of it first; the screens are the visual reference. Then fix the issues below. Screenshots of every page at 1440 px and 390 px in headless Chrome (synthetic bill only) are required BEFORE and AFTER, and you must look at the AFTER shots yourself and confirm each item is fixed before reporting.

## 1. Remove skeleton loaders everywhere
- Delete every grey placeholder bar and any shimmer/pulse animation. Nothing on screen should look like it is loading when nothing is loading.
- Dashboard "What you'll get": four static cards, each with a 34px tinted icon tile, a label and one line of plain text (Payable: "Amount due before and after the due date"; Units: "Units consumed this month"; Due date: "When to pay to avoid the late amount"; Checks: "Arithmetic checks on the printed figures"). Solid 1px border, no dashed outline.
- Bill details, Ask and Batch empty states: remove the "What will appear here" section entirely. Keep only the empty-state card.

## 2. Empty-state card (shared component)
Centered column inside one bordered card, 40px padding, 12px gap: icon tile → title → one line → button row. The button row is centered with a 12px gap: primary "Upload a bill" + secondary "Try a sample bill". Both are real buttons with identical height (44px), padding (0 20px), radius (8px) and font. No plain-text links with icons. Use this one component on Bill details, Ask and Batch (Batch has a single primary action). Replace the "▤" glyph with a Material icon in a tile like the others.

## 3. Sidebar
- Put the brand in Streamlit's sidebar header with `st.logo` (add an SVG at `assets/logo.svg`: the bolt tile + "PearlSense AI" wordmark in `--ps-on-amethyst`; `icon_image` = bolt tile only). The collapse chevron then sits on the same row as the brand. Remove the old brand block and the empty space above it.
- Style the collapse button: `--ps-on-amethyst-muted` icon, `--ps-on-amethyst` on hover, focus ring visible. Do not hide it.
- Hover must differ from active. Active: `--ps-amethyst-active` background, `--ps-on-amethyst` text, `--ps-on-amethyst-accent` icon, weight 600. Hover (inactive): `rgba(255,255,255,0.06)` background, `--ps-on-amethyst` text, weight unchanged. Only one item can look selected.
- Nav labels as in the design: "Dashboard", "Bill details", "Ask", "Batch".
- Footer: "Masking on" and "Privacy & how it works" share the same left edge (the nav item text edge), the same 14px size, and an 8px gap. The dot and the shield icon sit in the same 16px icon column.
- All nav items, brand and footer align to one left edge with 16px sidebar padding.

## 4. Page header
Title and status pill on one row with `align-items: center`. The subtitle sits under the title only. The pill never wraps. Content uses the full width up to `max-width: 1200px`, left-aligned with the header.

## 5. Dashboard drop zone and privacy card
- Drop zone (`[data-testid="stFileUploaderDropzone"]`): flex column, centered, 12px gap, min-height 220px.
  - Order: icon tile, "Drag a bill image here" (16px 600), "PNG or JPG · up to 10 MB" (13px, `--ps-text-muted`), then the Browse button.
  - Add the icon and title with CSS `::before` on a stable selector, or hide Streamlit's own instruction text and replace it. Don't use emotion/BaseWeb class names.
  - No permanent blue tint: `--ps-surface` at rest, `--ps-primary-soft` on hover or focus-within.
  - If the Streamlit 1.68 structure makes this unreliable, stop and report what is possible.
- Privacy card: move "How masking works →" inside the card as its last line. The privacy wording itself stays unchanged.

## 6. Batch
- Remove the "Files are made in a temporary folder…" line; the subtitle already covers it.
- Replace the single "i 10 bills found · 10 reviewed" badge with two chips: "10 bills found" (blue) and "10 reviewed" (teal; warning tint if reviewed < found). No icon text.
- Put the chips and "Generate CSVs" on one row, vertically centered, with a 12px gap. 16px space above the empty-state card.

## 7. Ask chips and focus
- Use `st.pills` for the 12 questions so the selected chip has a visible selected state (`--ps-primary-soft` background, `--ps-primary` border and text).
- Give chips and sample cards (and their buttons) the focus ring: 2px `--ps-primary` inside a 3px `--ps-focus` halo.

## 8. Consistency pass
- Every button: 44px min height, 8px radius, 0 20px padding, 15px 600.
- Gaps between sections: 24px. Gaps inside cards: 12px.
- One icon set (Material) at 20px, except tiles (icon size 18px inside a 34px tile). No text glyphs used as icons anywhere.

## Constraints
Preserve extraction, prompts, schemas, CSV contracts, the Decimal JSON writer, redaction behaviour, explicit approval (including zero detected regions) and privacy wording. The OCR-detection conflict with SPEC §5.4 is undecided: don't change it. No new dependencies, Streamlit stays pinned. Synthetic fixtures and fake clients in tests. Don't read `.env`, inspect challenge images or previews, make real model requests, stage, commit or push.

## Validation and report
Run full pytest, `ruff check`, `ruff format --check`, strict mypy, ground-truth validation and `export_trajectory.py check`.

Report:
1. Each numbered item above with "fixed" or "not possible" and why.
2. Before/after screenshot paths for every page at 1440 and 390.
3. Changed files.
4. Actual validation results.
5. Remaining manual checks for me.

Ali added: the design folder is at `<home>/Downloads/design-handoff` (written `<home>` because the trajectory check rejects a literal home path) (copied into `source/eval/ui/design-handoff/`).
