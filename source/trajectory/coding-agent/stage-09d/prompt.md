> Recorded verbatim, with one change: the example home path in section 2, item 8 was written `<home>`, the repository's own placeholder, because `export_trajectory.py check` rejects a literal home path.

# Stage 09d: Colour, engagement and interaction pass (PearlSense AI UI)

Save this prompt verbatim to `source/trajectory/coding-agent/stage-09d/prompt.md` and add its INDEX.md row (status: sanitized-pending-review) before starting.

## 1. Approved palette (owner decision)

This palette is approved by Ali as the PearlSense AI design system, inspired by 10Pearls product styling.

- Replace the UNVERIFIED brand tokens in `source/eval/ui/brand-reference.md` with these values, labelled "owner-approved palette (Ali, 2026-12-05)". Do not describe them as sourced from a website.
- Add a SPEC.md change-log entry: "§15.1: brand tokens are the owner-approved PearlSense palette instead of values extracted from the live site."
- Typography: system font stack `-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif`. No web fonts.
- Check every text/background pair with the existing contrast test (WCAG AA). If a pair fails, use the next darker step listed and report it.
- Set Streamlit's `primaryColor` to #326fd1.

| Role | Token | Value |
|---|---|---|
| Navy surface (sidebar, hero) | --ps-navy | #183462 |
| Accent (active nav, active tab, highlights, current-month bar) | --ps-accent | #2621f6 |
| Primary button / hover | --ps-primary / --ps-primary-hover | #326fd1 / #295bac |
| Icons on navy | --ps-icon-on-navy | #9a9ae2 |
| Secondary fill (chips, subtle backgrounds; never text) | --ps-sage | #a0c4b8 |
| Page / card / border | --ps-surface / --ps-surface-raised / --ps-border | #eff3f8 / #ffffff / #dfe7ef |
| Strong boundary (replaces #7a7c7f) | --ps-border-strong | #818ea1 |
| Text / secondary text (on cards only) | --ps-text / --ps-text-muted | #495057 / #6c757d |
| Focus ring | --ps-focus | #bfdbfe, 0.2rem ring |
| Success text / background | --ps-success / --ps-success-bg | #136c34 / #f4fcf7 |
| Warning text / background | --ps-warning / --ps-warning-bg | #816204 / #fefbf3 |
| Danger text / background | --ps-danger / --ps-danger-bg | #b32b23 / #fff5f5 |
| Chip tints: blue / teal / indigo (background / text) | --ps-chip-* | #f5f9ff / #295bac; #f3fbfb / #0b655b; #f7f7fe / #4547a9 |
| Chart history bars / current month | --ps-chart-bar / --ps-accent | #abc9fb / #2621f6 |
| Radius | --ps-radius | 6px controls, 12px cards |
| Motion | --ps-transition | 150ms ease-out |

All colours come from these tokens in `theme.py` and `assets/styles.css`. No hard-coded hex values in components.

## 2. Layout and colour changes

1. **Sidebar:**
   - Solid --ps-navy with the PearlSense AI wordmark in white.
   - Navigation uses built-in Material icons in --ps-icon-on-navy. The active item is highlighted with --ps-accent.
   - Keep only one "Privacy & how it works" link at the bottom and remove the long privacy paragraph.
2. **Header:** replace the three technical chips with one status pill, e.g. "Gemini · free tier · masking on". Use the warning style when redaction isn't fully reviewed.
3. **Dashboard:**
   - Hero on --ps-navy with a white title and a --ps-primary action.
   - KE / LESCO / IESCO chips in the blue / teal / indigo tints.
   - Sample-bill cards for available local training bills. Each card goes through the normal masked-preview and explicit-approval workflow; no shortcut.
   - The drop zone gets a blue hover and drag state.
   - Keep the single privacy statement and its expander, with the existing wording unchanged.
4. **Upload limit:**
   - "200MB" still appears. Put `[server] maxUploadSize = 10` in the `.streamlit/config.toml` that Streamlit actually loads, and make the drop zone text show 10 MB.
   - Keep the in-code size check.
5. **Empty states:**
   - Replace the "○" ring with a tinted icon tile, one short line and action buttons ("Upload a bill", "Try a sample bill").
   - On Bill details and Ask, show greyed skeleton preview cards of what will appear.
6. **KPI cards:** each metric gets a small coloured icon tile (payable: blue; units: teal; bill month: indigo). Status badges use the semantic colours.
7. **Chart:** history bars in --ps-chart-bar, current month in --ps-accent, neutral gridlines.
8. **Batch:**
   - Cut "Where the files go" to a one-line caption.
   - Before running, show "N bills found · N reviewed" for the selected folder.
   - Display folder paths relative to the repo only (never `<home>/...`) so screenshots don't expose local paths.
9. **Verbosity:** cut every page subtitle and helper text to one short line. No paragraph longer than two sentences outside the privacy expander.

## 3. Interaction and sticky tabs

10. **Fixed tab bar:** the in-page tab bar (`st.tabs`) stays visible while scrolling.
    - Wrap the tabs in `st.container(key="ps-tabs")` and target the generated `.st-key-ps-tabs` class. Do not rely on BaseWeb or emotion class names.
    - CSS: `position: sticky; top: <Streamlit header height>; z-index: 10;` with a --ps-surface background and a --ps-border bottom border, so content doesn't show through.
    - Active tab: --ps-accent 3px underline and --ps-text label. Inactive: --ps-text-muted, hover --ps-primary.
    - Each tab label gets a Material icon.
    - No custom JavaScript and no `components.html`.
    - If sticky can't be done reliably with stable selectors in the pinned Streamlit version, stop and tell me instead of using fragile selectors.
11. **Processing feedback:** while a bill is processed, show `st.status` with live steps (Masking → Extracting → Validating → Answering), each turning green when complete. Finish with `st.toast("Bill decoded")`. Failures show the danger style with a one-line reason.
12. **Ask page:**
    - Show the 12 standard questions as clickable chips (two rows, chip tints). Clicking a chip fills the question and runs it.
    - Answers appear in a card with a short fade-in.
    - The free-form question stays in the local log only, as now.
13. **Micro-interactions:**
    - Cards lift on hover (`translateY(-2px)`, soft shadow, --ps-transition). Buttons darken to --ps-primary-hover.
    - Chart bars show Altair tooltips (month, units, amount) and highlight on hover.
    - Level 1 output gets "Copy JSON" and download buttons.
    - Wrap all motion in `@media (prefers-reduced-motion: reduce)` to turn it off.

## 4. Constraints

- Preserve extraction, prompts, schemas, CSV contracts, the Decimal JSON writer, redaction behaviour, approval requirements (including when zero regions are detected) and privacy claims.
- The OCR-detection conflict with SPEC §5.4 is still undecided. Do not change its behaviour or wording; restate the conflict in your report.
- No original-image display, no unapproved Gemini requests, no new dependencies. Keep the Streamlit version pinned.
- `html.escape` on all dynamic content rendered through HTML.
- Synthetic fixtures and fake clients in tests. Do not read `.env`, inspect challenge images or previews, make real model requests, stage, commit or push.

## 5. Acceptance criteria

- Every §15.9 criterion still passes.
- The tab bar stays visible while scrolling at 1440, 1024, 768 and 390 px, with no layout jump or overlap with the Streamlit header.
- The focus ring is visible on the sidebar items, tabs, chips, cards and buttons. Every interaction works by keyboard and without hover.
- The drop zone shows 10 MB. No absolute paths appear anywhere in the UI.
- All text/background pairs pass WCAG AA.

## 6. Validation and report

Run full pytest, `ruff check`, `ruff format --check`, strict mypy, ground-truth validation and `export_trajectory.py check`. Update `source/eval/ui/README.md`.

Report:
1. The palette as applied, with contrast results and any adjusted pairs.
2. How sticky tabs were implemented (selector, Streamlit version), or why you stopped.
3. Changed files.
4. Actual validation results.
5. The open OCR-detection conflict.
6. Remaining manual checks for me (screenshots at 4 widths, keyboard pass, reduced-motion check, real Gemini run).


---

## Follow-up 1 (2026-12-06): the owner-approved design handoff replaces the palette

Ali interrupted the colour work and supplied a design handoff (README.md, tokens.css, six mockup screens), saved in `source/eval/ui/design-handoff/` (README and tokens only; the mockups were attached to the message). Prompt, verbatim:

# Stage 09d: Implement the approved UI design

Save this prompt verbatim to `source/trajectory/coding-agent/stage-09d/prompt.md` and add its INDEX.md row (status: sanitized-pending-review) before starting.

Implement the owner-approved design in `source/eval/ui/design-handoff/`. Read `README.md` first, then `tokens.css` and every file in `screens/`. Match layout, spacing, colours, states and copy as closely as Streamlit allows.

- Use `tokens.css` as the only colour source in `theme.py` and `assets/styles.css`. No hard-coded hex in components.
- Replace the UNVERIFIED tokens in `source/eval/ui/brand-reference.md` with these, labelled "10Pearls Design System (Indigo), Product UI layer, owner-approved (Ali, 2026-12-06)".
- Add a SPEC.md change-log entry: "§15.1: UI follows the owner-approved design handoff based on the 10Pearls Design System (Indigo)."
- Follow the README's Rules, Interaction, Contrast and Streamlit mapping sections exactly, including sticky tabs (stop and report if they can't be done with stable selectors), `[server] maxUploadSize = 10`, relative paths on Batch, and system fonts only.
- Bracketed text in the mockups means "keep the app's current wording or real data". Never ship brackets.
- Wherever Streamlit forces you away from the design, list it in your report rather than guessing.

## Constraints
Preserve extraction, prompts, schemas, CSV contracts, the Decimal JSON writer, redaction behaviour, explicit approval (including zero detected regions) and privacy wording. The OCR-detection conflict with SPEC §5.4 is undecided: don't change it, and restate it in your report. No original-image display, no unapproved Gemini requests, no new dependencies, Streamlit version stays pinned. Synthetic fixtures and fake clients in tests. Don't read `.env`, inspect challenge images or previews, make real model requests, stage, commit or push.

## Validation and report
Run full pytest, `ruff check`, `ruff format --check`, strict mypy, ground-truth validation and `export_trajectory.py check`. Update `source/eval/ui/README.md`.

Report: changed files, how sticky tabs were done, each deviation from the design, why, contrast results, actual validation results, the open OCR conflict, and remaining manual checks for me (screenshots at 1440/1024/768/390, keyboard pass, reduced motion, one real Gemini run).
