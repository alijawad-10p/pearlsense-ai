# PearlSense AI: UI design handoff

Owner-approved design for the Streamlit UI (Ali, 2026-12-06). Built on the 10Pearls Design System (Indigo), Product UI layer: Amethyst brand surface, indigo actions, warm grey neutrals, flat cards, standard system fonts.

**Implement from this folder. It is the single UI reference and replaces the palette in the stage 09d prompt.**

| File | What it is |
|---|---|
| `tokens.css` | Every colour, font, size, radius and motion value. Copy into `assets/styles.css` / `theme.py` as the only source of colours. |
| `screens/Main.dc.html` | 1 · Dashboard (empty state) |
| `screens/BillDetails.dc.html` | 2 · Bill details with sticky tabs |
| `screens/Ask.dc.html` | 3 · Ask with question chips |
| `screens/Batch.dc.html` | 4 · Batch |
| `screens/Sidebar.dc.html` | Shared navy sidebar |
| `screens/Guide.dc.html` | Tokens, component states, contrast rules, Streamlit mapping |
| `screens/*.png` (optional) | Exported pictures of each screen, if Ali adds them |

The `.dc.html` files are design-tool mockups, not Streamlit code. Read them for layout, exact inline style values, copy and states. Ignore `<x-dc>`, `<sc-for>`, `<sc-if>`, `<dc-import>`, `support.js` and the `DCLogic` script; they are the mockup runtime. Values computed in each file's `renderVals()` (chip styles, tab states, KPI tiles) are part of the design.

## Rules

- **Bracketed text is a placeholder.** `[Existing privacy statement, wording unchanged]`, `[question label]`, `[check name]`, `[amount]`, `[bill_id]` mean: use the app's current wording or real data. Never ship brackets.
- **"Sample" figures are illustrative** (312 kWh, the chart heights). Real values come from the pipeline.
- **Fonts:** system stack only (`--ps-font`). No web fonts; the app works offline.
- **No emoji, no gradients, no coloured left-border cards.** Icons are Material icons (`:material/...:`) in Streamlit or inline stroke SVG in custom HTML.
- **All dynamic text in custom HTML goes through `html.escape`.**

## Screens

### Shared shell
- **Sidebar:** `--ps-amethyst` background, "PearlSense AI" wordmark with a bolt tile in `--ps-primary`. Nav items: Dashboard, Bill details, Ask, Batch, each with an icon, 44px tall, radius 8px. Active item: `--ps-amethyst-active` background, `--ps-on-amethyst` text, `--ps-on-amethyst-accent` icon. Inactive: `--ps-on-amethyst-muted`. At the bottom: a "Masking on" status with a teal dot, and one "Privacy & how it works" link.
- **Page header:** page title (26px, 700) on the left. One status pill on the right, "Gemini · free tier · masking on", success tint; warning tint when redaction is not fully reviewed. Secondary line under the title in `--ps-text-body`.
- **Page:** `--ps-canvas` background, 28px 40px padding, 20 to 24px gaps between sections.

### 1 · Dashboard (`Main.dc.html`)
1. **Hero card:** Amethyst, radius 12, 40px padding.
   - Content: eyebrow "UTILITY BILL DECODER", headline "Read any electricity bill in seconds." with "seconds" in `--ps-on-amethyst-accent`, one subline, KE / LESCO / IESCO chips.
   - Actions on the right: primary "Upload a bill" and outline "Try a sample bill".
2. **Drop zone** (2/3 width): 2px dashed `--ps-border-strong`, hover `--ps-primary-soft` with a `--ps-primary-border-hover` border. Contents: icon tile, "Drag a bill image here", "PNG or JPG · up to 10 MB", "Browse files".
3. **Privacy card** (1/3 width): shield tile, the existing privacy statement unchanged, "How masking works →" link.
4. **Sample bills:** three cards (KE, LESCO, IESCO), each with an abstract preview block, provider chip, "Training set · masked preview first" and a "Preview masked bill" button. Each card enters the normal masked-preview + explicit-approval flow; no shortcut. Cards lift on hover.
5. **What you'll get:** four dashed skeleton cards (Payable, Units, Due date, Checks) on `--ps-surface-subtle`.

### 2 · Bill details (`BillDetails.dc.html`)
1. **Header:** bill title and "Bill month … ".
2. **Processing strip:** "Bill decoded" plus four completed steps with check badges: Masking, Extracting, Validating, Answering. While running, use `st.status` with the same steps, then `st.toast("Bill decoded")`. A failure shows the danger style with a one-line reason.
3. **Sticky tab bar:** Overview, Level 1 JSON, Checks, History, each with an icon.
   - Active tab: 3px `--ps-primary` underline, `--ps-text` label. Inactive: `--ps-text-body`, hover `--ps-primary`.
   - Stays visible while scrolling, on a `--ps-canvas` background with a bottom border.
4. **Overview tab:**
   - Four KPI cards: Payable (blue tile), Units (teal), Due date (amber), Checks (teal). Each has a 34px icon tile, an uppercase label, a 28px 800 tabular value and a note.
   - Units chart (2/3 width): 12 bars in `--ps-chart-bar`, the current month in `--ps-primary`, hover `--ps-chart-bar-hover`, with month/units/amount tooltips and a legend.
   - Charges card (1/3 width) with the Payable total.
5. **Level 1 JSON tab:** dark code block (`#211f26`) plus "Copy JSON" and "Download" buttons.
6. **Checks tab:** rows of check ID + name + a Pass / Review / Error badge.
7. **History tab:** the printed history table.

### 3 · Ask (`Ask.dc.html`)
- **Question chips:** 12 chips in a 6-column grid (two rows). Each chip has a numbered badge, tinted by group (Q1–4 blue, Q5–8 teal, Q9–12 amber), and the question's short label. The selected chip gets a `--ps-primary` badge and a `--ps-primary-soft` background. Clicking a chip fills the question and runs it.
- **Free-text input:** with an "Ask" button. The free-form question stays in the local log only.
- **Answer card:** fades in (240ms; none under reduced motion). It shows the Q badge and question, a one-sentence answer at 22px 700, one or two lines on how it was worked out, and "Deterministic" / "Source: Level 1 fields" tags.
- **Empty state:** an icon tile and "Pick a question to see the answer."

### 4 · Batch (`Batch.dc.html`)
- **Header line:** "Writes output/level1.csv and output/level2.csv."
- **Controls:** a folder selector showing **relative paths only** (never `/Users/...`), "N bills found" and "N reviewed" chips, and a "Run batch" button.
- **Results:** a progress bar plus a table (Bill ID, Provider, Status badge, Calls) and two CSV download buttons.

## Interaction

- Hover: cards lift by translateY(-2px) and take `--ps-shadow-hover`. Buttons darken to `--ps-primary-hover`. Secondary buttons and chips get a `--ps-primary-soft` background.
- Transitions are `--ps-duration` with `--ps-ease`. Turn all motion off under `@media (prefers-reduced-motion: reduce)`.
- Every control: minimum 44px tall, with a visible focus ring (`box-shadow: 0 0 0 3px var(--ps-focus)`). Everything works by keyboard and without hover.

## Contrast rules (computed)

| Pair | Ratio | Rule |
|---|---|---|
| white on `#4f50d8` | 5.9:1 | button fill |
| white on `#6366f1` | 4.4:1 | **fails**: never put text on it |
| `#166e65` on `#e8f7f5` | 5.5:1 | success / LESCO text |
| `#7a4e09` on `#fef7ec` | 6.8:1 | warning / IESCO text |
| `#3d3eb0` on `#eef0fe` | 7.4:1 | KE chip text |
| `#c42828` on `#ffeeee` | 5.1:1 | danger text |
| `#6f6d78` on `#fdfcfd` | 5.0:1 | muted text on cards only |
| `#6f6d78` on `#eeedef` | 4.35:1 | **fails**: use `#47454e` on the page canvas |
| `#2aa69a` on white | 2.9:1 | teal dots only, never text |
| `#b5b2bc` on `#201b4e` | 7.6:1 | muted text on amethyst |

## Streamlit mapping

| Element | Streamlit | Notes |
|---|---|---|
| Theme | `.streamlit/config.toml` | `primaryColor="#4f50d8"`, `backgroundColor="#eeedef"`, `secondaryBackgroundColor="#fdfcfd"`, `textColor="#211f26"`, `font="sans serif"`; `[server] maxUploadSize = 10` |
| Fonts | `assets/styles.css` | `font-family: var(--ps-font)` on the app root |
| Sidebar | `st.navigation` + `st.Page(icon=":material/…:")` | Style `[data-testid="stSidebar"]` with the amethyst tokens |
| Status pill | `components.status_pill()` | One pill; warning variant |
| Hero | `st.container(key="ps-hero")` | Style `.st-key-ps-hero`; buttons via `st.button` / `st.page_link` |
| Drop zone | `st.file_uploader` | Style `[data-testid="stFileUploaderDropzone"]`; text shows 10 MB |
| Sample cards | `st.columns(3)` + `st.container(border=True, key=…)` | Normal masked preview + approval flow |
| Processing | `st.status` + `st.toast` | Four named steps |
| Sticky tabs | `st.container(key="ps-tabs")` wrapping `st.tabs` | `.st-key-ps-tabs [role="tablist"]{position:sticky;top:<header height>;z-index:10;background:var(--ps-canvas)}`. Use only stable `st-key-*` / `data-testid` / ARIA selectors. If sticky cannot be done reliably in the pinned Streamlit version, stop and report. |
| KPI cards | `components.kpi_card()` via `st.markdown(unsafe_allow_html=True)` | `html.escape` all values |
| Chart | `st.altair_chart` | Colours from tokens; tooltips |
| Question chips | `st.pills` or a `st.button` grid | Click runs the question |
| Level 1 JSON | `st.code(language="json")` + `st.download_button` | `st.code` has a built-in copy button |
| Batch | `st.progress` + `st.dataframe` | Relative paths only |

## Do not change

Extraction, prompts, schemas, CSV contracts, the Decimal JSON writer, redaction behaviour, explicit approval (including when zero regions are detected) and privacy wording. Do not display original images or send unapproved Gemini requests.

The OCR auto-detection conflict with SPEC §5.4 is still undecided. Leave its behaviour and wording as they are.
