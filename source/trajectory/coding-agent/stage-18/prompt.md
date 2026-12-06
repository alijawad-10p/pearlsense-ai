# Coding-agent prompt: stage 18, Streamlit UI planning

- Tool: Claude Code (VS Code extension)
- Source: user message in the current Claude Code session, copied from the session
- Received: 2026-12-05
- Stage numbering: "Stage 18" is the label chosen for this record, following the stage-17 record. Undocumented earlier work is not reconstructed here.
- This first prompt asks for a plan only. No implementation file was created and no Gemini request was made. Follow-up prompts are appended below in their own sections.
- Review status: not yet reviewed
- The prompt is between the `~~~~` fences, unmodified.

~~~~text
We’re starting Stage 18: Streamlit UI for the Utility Bill Decoder.

Before implementing anything, inspect the existing `SPEC.md`, especially the UI requirements and defined visual design/color scheme, along with the current backend structure and tests.

I want a focused implementation plan covering:

1. **UI requirements:** Identify the specified screens, user flows, components and interactions. Follow the existing color scheme, typography and visual design exactly. Do not invent or substitute styling decisions.
2. **Architecture:** Explain how Streamlit will integrate with the existing Python pipeline, extraction, redaction approval, structured answers, freeform Q&A and CSV export. Reuse existing functionality rather than duplicating it.
3. **File structure:** Propose the required UI files (`app.py`, `theme.py`, `components.py` and any necessary assets), following the existing project conventions.
4. **Implementation sequence:** Break the work into small, logical steps with focused tests.
5. **Validation:** Specify the relevant UI tests and full-suite checks.

Constraints:
- Keep the existing Python backend. Do not introduce React, FastAPI or another backend layer.
- Do not modify extraction prompts, ground truth, evaluation scoring or the approved Stage 17 freeform contract.
- Do not make live Gemini requests or inspect `.env`.
- Do not modify generated CSVs or either `.stale` file.
- Avoid unnecessary dependencies and architectural complexity.
- Follow `SPEC.md`; if a requirement is ambiguous or missing, ask me instead of inventing a solution.

**Trajectory is mandatory:** Treat this as Stage 18. Preserve the exact implementation prompt and subsequent follow-ups in `source/trajectory/coding-agent/stage-18/prompt.md`. Record actual implementation decisions, changed files, tests and outcomes in `outcome.md`, and maintain `source/trajectory/INDEX.md`. Do not reconstruct undocumented history.

Do not modify or create implementation files yet. Do not stage or commit anything. First return the implementation plan, including any questions or specification gaps that need my decision.
~~~~

## Follow-up 1 (2026-12-05): decisions on the plan, start of SPEC stage 9a

The follow-up is between the `~~~~` fences, unmodified.

~~~~text
I've reviewed the plan. Proceed with the following decisions:

1. Use the existing colors and design tokens defined in SPEC.md. Do not fetch the live 10Pearls website or derive a separate palette. If any required token is missing from the spec, flag it for my decision.
2. Use the specified font. If none is defined, use a system sans-serif fallback. No external font dependencies without approval.
3. The UI must support real Gemini extraction when explicitly triggered by the user. No automatic model calls on page load or navigation. Preserve existing cache behavior.
4. Batch outputs must go to a temporary directory and be offered as downloads. Never overwrite the committed output CSVs.
5. No sample-bill picker. Start with bill upload.
6. Do not invent a logo or wordmark. Follow the PearlSense AI header requirements in SPEC.md.
7. Screenshots should use empty states or mocked data, without actual bill images.
8. Keep this as Stage 18. Treat SPEC stages 9a and 9b as internal implementation gates, not separate trajectory stages. Update the existing Stage 18 outcome record as work progresses.

Before implementation, verify the proposed integrations against the actual backend functions, signatures and side effects. Pay particular attention to redaction approval, navigation without re-extraction, batch processing and temporary CSV generation.

Start with Stage 9a only:
- Implement the UI foundation and app shell.
- Follow SPEC.md exactly.
- Add focused tests.
- Do not begin the functional screens in Stage 9b until I review and approve the foundation.

Maintain the Stage 18 trajectory throughout. Preserve the exact prompts and follow-ups, record actual changes and test results, and keep INDEX updated.

Do not stage or commit anything. Do not modify the frozen extraction prompts, ground truth, evaluation scoring, Stage 17 freeform contract, existing output CSVs or either .stale file.

Return the Stage 9a implementation for review, including changed files, tests, validation results and any remaining specification gaps.
~~~~

## Follow-up 2 (2026-12-05): brand colour tokens from the live 10pearls.com site

This follow-up authorizes the website fetch that SPEC §15.1 describes and that follow-up 1 had waived. It is between the `~~~~` fences, unmodified.

~~~~text
We need to resolve the missing UI colour tokens using the official 10Pearls website as the source: https://10pearls.com/

Please inspect the live website's HTML, linked stylesheets, CSS custom properties and relevant component styles.

1. Extract the actual colour values used by the website, including primary, secondary, accent, background, surface, text, border and status colours where available.
2. Record each exact value alongside its source: CSS variable or selector, stylesheet URL and retrieval date.
3. Inspect the site's font declarations and identify the actual fonts and their sources.
4. Map the extracted values to the 18 required `--ps-*` tokens in `SPEC.md` and `eval/ui/brand-reference.md`.
5. Clearly distinguish:
   - Exact values found in the website CSS.
   - Values that can be mapped directly by their established role.
   - Values that cannot be established from the website.
6. Do not invent shades, generate tints, extrapolate missing values or substitute arbitrary colours just to fill all 18 tokens. Leave unsupported tokens marked `UNVERIFIED` and report them to me.
7. Check whether the extracted colours meet the contrast requirements in SPEC §15.7. Report failures rather than silently changing values.

Use a scratch directory outside the repository for downloaded website assets. Do not modify implementation files yet.

Update the existing Stage 18 outcome with the research findings and source references. Preserve the original trajectory content. Do not stage or commit anything.

Return the extracted palette, token mapping, font findings, contrast results and any unresolved tokens for my review.
~~~~

## Follow-up 3 (2026-12-05): brand inspection through a browser integration

It is between the `~~~~` fences, unmodified.

~~~~text
Please complete the 10Pearls brand inspection yourself using Chrome DevTools or any browser integration available in your environment.

Website: https://10pearls.com/

The previous terminal-based attempts failed because the domain could not be reached. I want you to try the browser-based approach now.

1. Open the official website in a browser and check whether it loads.
2. Inspect the rendered page using DevTools.
3. Collect computed styles from these elements:
   - Header and navigation
   - Primary and secondary buttons
   - Links
   - Main headings
   - Body text
   - Page background and content surfaces
   - Footer
   - Accent icons or other distinctive elements
4. Capture the actual computed color values, font families, font weights, border colors and shadow values.
5. Inspect the linked stylesheets and CSS custom properties where possible.
6. Map the findings to all 18 required `--ps-*` tokens in `SPEC.md`.
7. Run the contrast checks required by SPEC §15.7.

For every value, record the actual selector, computed property, value and source URL. Distinguish exact findings from mappings that require interpretation. Leave anything unsupported as `UNVERIFIED`. Do not invent shades or derive missing colors.

If the browser cannot reach the website or you cannot access DevTools, report the exact limitation. Do not work around network restrictions using proxies, VPNs or alternate DNS servers.

Do not modify UI implementation files or populate the theme tokens yet. Update the existing Stage 18 outcome with the findings, preserving all previous entries.

Nothing should be staged or committed. Return the complete palette, token mapping, font findings and contrast results for my review.
~~~~

## Follow-up 4 (2026-12-05): brand evidence from the Pulse design-system site (host redacted at owner review) (data not yet attached)

The message refers to extracted JSON that was not in it ("I'll provide the JSON in the next message if needed"). It is between the `~~~~` fences, unmodified.

~~~~text
The browser inspection output from the Pulse design-system site (host redacted at owner review) is available. Treat Pulse as a valid 10Pearls design-system reference, even though it is a subdomain.

Please review the extracted CSS variables and computed styles below (I'll provide the JSON in the next message if needed).

Tasks:
1. Inspect the existing Stage 9a theme tokens and their intended semantic roles in `SPEC.md`.
2. Map the observed values to the 18 `--ps-*` tokens where the evidence supports it.
3. Use Proxima Nova as the font reference. Do not download or bundle font files.
4. Distinguish likely shared brand styles from framework defaults (PrimeReact/Bootstrap). Do not automatically treat every framework palette value as a brand token.
5. For competing primary colours (`#2621F6` and `#3B82F6`), inspect actual usage in the extracted data and current reference evidence. If the intended brand primary cannot be established, leave it UNVERIFIED.
6. Calculate WCAG AA contrast for the proposed foreground/background combinations.
7. Update the Stage 18 outcome with the evidence, mappings, uncertainties and contrast results. Preserve historical content and append an addendum.
8. Update implementation only for values that are sufficiently supported. Do not guess missing tokens.

Do not change application layout, frozen prompts, evaluation logic, ground truth, output CSVs or unrelated files. Do not start Stage 9b. Do not stage, commit or push.

Run the focused theme tests, full test suite, lint, formatting and strict type checks. Report exact changed files and results.
~~~~

## Follow-up 5 (2026-12-05): the Pulse extraction data

Supplies the data follow-up 4 referred to, which Ali says came from his own browser inspection (relayed from another assistant's output). It is between the `~~~~` fences, unmodified.

~~~~text
You're right. The inspection JSON is in my ChatGPT conversation. Here is the extracted data.

**Page inspected**
- URL: the Pulse design-system site (host redacted at owner review)
- Timestamp: `2026-12-05T16:41:50.163Z`

**Root CSS custom properties**

```json
{
  "--surface-a": "#ffffff",
  "--surface-b": "#f8f9fa",
  "--surface-c": "#e9ecef",
  "--surface-d": "#dee2e6",
  "--surface-e": "#ffffff",
  "--surface-f": "#ffffff",
  "--text-color": "#495057",
  "--text-color-secondary": "#6c757d",
  "--primary-color": "#3B82F6",
  "--primary-color-text": "#ffffff",
  "--surface-ground": "#eff3f8",
  "--surface-section": "#ffffff",
  "--surface-card": "#ffffff",
  "--surface-overlay": "#ffffff",
  "--surface-border": "#dfe7ef",
  "--surface-hover": "#f6f9fc",
  "--focus-ring": "0 0 0 .2rem #BFDBFE",
  "--border-radius": "6px",
  "--blue-500": "#3b82f6",
  "--blue-600": "#326fd1",
  "--blue-700": "#295bac",
  "--blue-800": "#204887",
  "--blue-900": "#183462",
  "--primary-500": "#3b82f6",
  "--primary-600": "#326fd1",
  "--primary-700": "#295bac",
  "--primary-800": "#204887",
  "--primary-900": "#183462",
  "--bs-primary": "#2621f6",
  "--bs-secondary": "#a0c4b8",
  "--bs-success": "#198754",
  "--bs-info": "#0dcaf0",
  "--bs-warning": "#ffc107",
  "--bs-danger": "#dc3545",
  "--bs-light": "#f8f9fa",
  "--bs-dark": "#212529",
  "--bs-body-color": "#212529",
  "--bs-body-bg": "#fff",
  "--bs-body-font-family": "\"Proxima Nova\", sans-serif",
  "--bs-font-sans-serif": "\"Proxima Nova\", sans-serif",
  "--font-family": "-apple-system, BlinkMacSystemFont, Segoe UI, Roboto, Helvetica, Arial, sans-serif, Apple Color Emoji, Segoe UI Emoji, Segoe UI Symbol"
}
```

Other available palette variables include the full `--surface-0` through `--surface-900`, `--gray-50` through `--gray-900`, and blue, green, yellow, cyan, pink, indigo, teal, orange, bluegray, purple and red ramps from 50 through 900. The full values were also captured in the original inspection output.

**Computed element styles**

```json
{
  "navigation": {
    "selector": "nav a",
    "color": "rgb(33, 33, 33)",
    "backgroundColor": "rgba(0, 0, 0, 0)",
    "borderColor": "rgb(33, 33, 33)",
    "fontFamily": "\"Proxima Nova\", sans-serif",
    "fontSize": "16px",
    "fontWeight": "400",
    "boxShadow": "none"
  },
  "primaryButton": {
    "selector": "button, a[class*='button'], a[class*='btn']",
    "color": "rgb(33, 37, 41)",
    "backgroundColor": "rgba(0, 0, 0, 0)",
    "borderColor": "rgba(0, 0, 0, 0)",
    "fontFamily": "\"Proxima Nova\", sans-serif",
    "fontSize": "16px",
    "fontWeight": "600",
    "boxShadow": "none"
  },
  "subheading": {
    "selector": "h2",
    "color": "rgb(33, 33, 33)",
    "backgroundColor": "rgba(0, 0, 0, 0)",
    "borderColor": "rgb(33, 33, 33)",
    "fontFamily": "\"Proxima Nova\", sans-serif",
    "fontSize": "36px",
    "fontWeight": "700",
    "boxShadow": "none"
  },
  "footer": {
    "selector": "footer",
    "color": "rgb(33, 37, 41)",
    "backgroundColor": "rgba(0, 0, 0, 0)",
    "borderColor": "rgb(33, 37, 41)",
    "fontFamily": "\"Proxima Nova\", sans-serif",
    "fontSize": "14px",
    "fontWeight": "400",
    "boxShadow": "none"
  },
  "icon": {
    "selector": "svg",
    "color": "rgb(154, 154, 226)",
    "backgroundColor": "rgba(0, 0, 0, 0)",
    "borderColor": "rgb(154, 154, 226)",
    "fontFamily": "feather",
    "fontSize": "16px",
    "fontWeight": "400",
    "boxShadow": "none"
  }
}
```

The script's computed root values were `Times`, black text and transparent background. Treat those as unreliable because the actual content elements use different styles.

**Important interpretation**
- `#3B82F6` is present in the component theme variables (`--primary-color`, `--blue-500`, `--primary-500`).
- `#2621F6` is present in Bootstrap's `--bs-primary`.
- Neither colour appeared as the computed background of the selected primary-button element. That selector may not have matched the actual CTA.
- Navigation and heading text were dark, and Proxima Nova was used by the inspected content elements.

Please use this evidence, inspect the existing SPEC and Stage 9a implementation, and distinguish framework defaults from actual brand usage. Do not treat either blue as the confirmed 10Pearls brand primary without stronger evidence.

Continue with the mapping, contrast calculations and Stage 18 outcome addendum as requested. Leave unsupported values UNVERIFIED. Do not start Stage 9b, stage, commit or push.
~~~~

## Follow-up 6 (2026-12-05): finish SPEC stage 9a, validate, commit it, plan stage 9b

It is between the `~~~~` fences, unmodified.

~~~~text
Stage 9a review is complete enough to proceed. I want to move forward with implementation rather than spend more time on visual inspection.

Please proceed with the following:

1. **Finalize the current theme foundation**
   - Keep the five evidenced colour values already implemented.
   - Keep unsupported colour tokens explicitly UNVERIFIED. Do not invent values or adopt framework defaults just to fill them.
   - Keep Proxima Nova with the existing system fallback.
   - Preserve the current spacing, typography scale, radii and shadow decisions from the SPEC.
   - Do not spend more time inspecting the website or refining cosmetics.

2. **Complete Stage 9a**
   - Check the existing implementation against SPEC §15.
   - Fix any functional or structural gaps.
   - Keep all styling centralized in `theme.py` and `assets/styles.css`.
   - Do not introduce inline styles, new dependencies or unnecessary abstractions.
   - Ensure all dynamic HTML values are escaped.
   - Keep accessibility requirements in place. Where a colour is unresolved, document the limitation rather than silently weakening the requirement.

3. **Validation**
   - Run focused UI tests and the full test suite.
   - Run Ruff, format check, strict mypy, ground-truth validation and trajectory checks.
   - Verify that frozen prompts, ground truth, evaluation data, output CSVs and stale files remain unchanged.
   - Check the actual Git diff and ensure no unrelated files are included.

4. **Trajectory**
   - Capture the implementation work in the Stage 18 trajectory.
   - Record the actual work performed, decisions, test results and remaining limitations.
   - Preserve earlier prompt and outcome history. Append an outcome entry rather than rewriting history.
   - Include the implementation trajectory before staging anything.

5. **Commit**
   - Once Stage 9a passes review and validation, stage only its explicitly approved files.
   - Create a dedicated Stage 9a commit.
   - Do not push.

6. **Next stage**
   - After the commit, prepare the Stage 9b implementation plan covering the Dashboard flow, Bill Details, Q&A and Batch Results.
   - Do not begin Stage 9b implementation until I review the Stage 9a checkpoint.

Important constraints:
- No Gemini API requests during implementation or tests.
- Do not read `.env`.
- Do not inspect or expose actual bill images.
- Do not modify frozen prompts, scoring, ground truth or existing evaluation outputs.
- Do not change the existing backend architecture or introduce another abstraction layer.
- Follow the existing SPEC. Do not invent UI features or styling decisions.

First inspect the current Git state and trajectory, then proceed. Report exact files changed, validation results and commit hash.
~~~~

## Follow-up 7 (2026-12-05: SPEC stage 9b go-ahead with four decisions)

Stage 9b is an internal gate of Stage 18 (follow-up 1, decision 8). Ali interrupted the first tool call this message started (a housekeeping commit and this record), so none of its actions ran; it was answered after the interruption with the read-only report asked for in follow-up 8. It is between the `~~~~` fences, unmodified.

~~~~text
Stage 9a is accepted as the implementation checkpoint. Proceed with Stage 9b.

My decisions:

1. Build a separate `GeminiClient(settings, log)` for free-form Q&A. Do not modify Extractor or expose its private client.
2. Load settings lazily on explicit Extract or Ask actions. If configuration or the API key is missing, show a clear error state. No model calls on load or navigation.
3. Default the batch directory to `Challenge - 001/test/bills` only if it exists. Otherwise leave it empty. Validate the selected directory before processing.
4. Do not block implementation on unresolved colours. Preserve UNVERIFIED tokens. Do not invent brand colours or substitute framework defaults.

Before implementation:
- Inspect the current Git state and the Stage 9b dependencies.
- Resolve the uncommitted Stage 9a hash-reference documentation edits separately. Do not mix them into the Stage 9b commit.
- Create the Stage 9b trajectory prompt before implementation.

Implementation:
- Follow the existing Stage 9b plan and SPEC §15 exactly.
- Build the Dashboard upload, local redaction review, approval and extraction flow first.
- Then implement Overview and Bill Details.
- Then Q&A with the 12 standard answers and free-form questions.
- Finally implement Batch Results using the existing processing and exporter functions.
- Keep the UI thin. No unnecessary abstraction layers or backend redesign.
- Keep all model calls behind explicit user actions.
- Preserve session state when navigating between pages.
- Keep batch output isolated in a temporary directory. Never overwrite committed CSVs.
- Escape all model-generated and user-provided content before rendering.
- Do not expose original bill images or sensitive data in screenshots or logs.

Work incrementally, but capture the complete implementation trajectory, including decisions, changed files, test results and deviations.

Validation:
- Add focused tests for each functional flow, using mocks/fakes.
- Test redaction approval and approval withdrawal.
- Test configuration errors and ensure no accidental model calls.
- Test session persistence across navigation.
- Test batch verification and downloads without modifying repository outputs.
- Run the full test suite, Ruff, format check, strict mypy, ground-truth validation and trajectory checks.
- Verify frozen prompts, evaluation data, output CSVs and stale files remain unchanged.

Commit discipline:
- Complete the trajectory record before staging.
- Inspect the exact diff and stage explicit paths only.
- Commit Stage 9b separately with a descriptive one-line message.
- No push.
- Do not start cosmetic redesign or invent missing design tokens.

Proceed with implementation. Stop and report if a genuine SPEC ambiguity or architectural blocker prevents a safe implementation.
~~~~

## Follow-up 8 (2026-12-05: read-only status report and one-pass plan)

The reply was a report only; no file was changed. It is between the `~~~~` fences, unmodified.

~~~~text
Inspect the current repository and report the implementation state, focusing on the Streamlit UI.

Cover only:
1. What UI components and workflows are already implemented.
2. Which backend functions are available and how the UI currently uses them.
3. What is incomplete or missing against the challenge requirements.
4. Any integration issues, known bugs or blockers.
5. The files that would need changes to complete the UI.

Also propose a concise, consolidated implementation plan to finish the UI in one pass, reusing existing code and decisions.

Do not modify files, run Gemini requests, inspect challenge images or previews, read `.env`, or stage, commit or push anything. Avoid re-reviewing settled architecture or unrelated backend code. Keep the report concise and evidence-based.
~~~~

## Follow-up 9 (2026-12-05: implement stage 9b in one pass)

This is the prompt the stage 9b implementation followed. The stage 9a hash-reference edits it mentions are `INDEX.md` rows `ca-18-p` and `ca-18-o` (commit `8b24969`) and outcome Entry 8, both uncommitted. It is between the `~~~~` fences, unmodified.

~~~~text
Implement Stage 9b: complete the Streamlit UI in one pass, following the existing SPEC §15 and the agreed architecture.

First, inspect the existing UI foundation and backend interfaces. Reuse existing functions and components. Do not revisit settled architecture or modify extraction, prompts, schemas, calculations, CSV contracts or redaction logic.

**Implementation**
- Add the small `ui_flow.py` module for session state and backend orchestration.
- Complete all six UI areas: Dashboard/upload and redaction review, extraction progress, bill overview, six Bill Details tabs, Ask About This Bill, and Batch Results.
- Implement the complete upload → detection → masked preview → correction → explicit approval → extraction workflow. Any region change must withdraw approval. Zero detected regions still require explicit approval.
- Keep temporary uploads available until extraction completes, then clean them up. Generate safe internal bill IDs; never display them.
- Use the existing `process_bill`, `process_folder`, standard answers, free-form answer and exporter functions. Do not duplicate backend logic.
- Free-form questions must use validated bill data only, never the original image.
- Batch processing must validate the templates, show progress and per-bill results, verify both CSVs, and provide downloads without overwriting or modifying the repository's existing output files.
- Handle missing configuration, API-key errors, quota errors, extraction failures, validation failures and unavailable chart colours with clear UI states. Never silently bypass redaction or approval.
- Keep the interface polished, responsive and consistent with the existing evidenced design tokens. Do not guess the remaining unverified brand tokens.
- Show the model as “Configured on first request” until settings are loaded; then show the actual model.
- Use existing components for late-payment information; do not add a new timeline component.
- Do not add an original-image display toggle.

**Tests and acceptance**
- Add focused tests for session persistence, upload lifecycle, approval and approval withdrawal, extraction gating, configuration failures with zero model calls, free-form input boundaries, batch verification/downloads and output-file isolation.
- Use synthetic images and fake extractors/clients only. No real Gemini requests during tests.
- Add Streamlit AppTest coverage where practical.
- Update `eval/ui/README.md` with the manual acceptance checks, including UI/CSV consistency, keyboard navigation, responsive widths and visual review.
- Preserve existing functionality and all settled privacy constraints.

**Trajectory and validation**
- Preserve this actual implementation prompt verbatim in the Stage 9b trajectory. Record implementation decisions and results separately in the outcome. Include the outstanding Stage 9a hash-reference edits and this follow-up in the trajectory, without inventing historical details.
- Run the full pytest suite, Ruff, format check, strict mypy, ground-truth validation and trajectory validation.
- Verify frozen prompt/schema references and existing CSV files remain unchanged.

Do not inspect, open or process challenge images or previews as part of development or testing. Do not read `.env`, make real model requests, stage, commit or push anything. Do not perform the Stage 9a housekeeping commit.

Implement the complete UI now rather than stopping after a plan. At the end, report changed files, completed workflows, test results, remaining limitations and exact Git status.
~~~~

## Follow-up 10 (2026-12-05: read-only Stage 9b review)

The reply was a report only; no file was changed. Its findings are summarised in `outcome.md` Entry 10. The prompt, unmodified:

~~~~text
Perform a read-only Stage 9b review covering both functional quality and visual UX.

**1. Functional audit**
Review session persistence, redaction approval integrity, upload cleanup, extraction gating, free-form privacy, batch verification, downloads and error handling. Identify only material defects.

**2. Design and UX audit**
Review the current implementation of all six screens. Assess visual hierarchy, navigation, information density, typography, spacing, colour usage, interaction clarity, empty states and responsive behaviour.

The current design feels boring and unintuitive. Treat this as a product redesign opportunity, not a minor CSS polish. Propose a cohesive, premium, modern utility-bill intelligence dashboard that makes the main workflows immediately understandable and engaging.

For each screen, describe the current UX problem and the concrete redesign. Prioritize changes that can be implemented with the existing Streamlit stack and minimal additional dependencies.

**3. Trajectory**
Inspect the two Stage 18 warnings and identify the exact review or correction required. Check the Stage 9a hash-reference records.

Do not modify files, inspect challenge images or previews, read `.env`, make model requests, or stage/commit/push anything.

Return actionable findings with file references, severity and a consolidated redesign plan. Do not implement yet.
~~~~

## Follow-up 11 (2026-12-05: implement the Stage 9b redesign and the review's functional fixes)

The prompt the redesign followed, unmodified. The reviewed finding F7 rests on a premise the code contradicts; see `outcome.md` Entry 10.

~~~~text
Implement the Stage 9b UX redesign and the functional fixes from the review in one pass.

The current UI is functional but visually boring and unintuitive. Make it feel like a polished, premium utility-bill intelligence product, not a default Streamlit application.

**Design decisions**
- Use a restrained neutral primary (`#212529` with white text) for now. Do not invent or claim a 10Pearls brand colour.
- Retain the five verified Pulse colour tokens. Keep the other 14 UNVERIFIED.
- Improve card boundaries to meet the 3:1 non-text contrast requirement.
- Prioritize visual hierarchy, typography, spacing, clear actions and responsive layouts.
- No new dependencies.

**Redesign all six screens**
1. Dashboard: clear value proposition, compact three-step workflow and prominent upload target. Keep privacy details accessible without letting them dominate.
2. Redaction review: two-pane masked-preview and region-list workspace, clear masked-region status, and one prominent approval action. Preserve explicit approval for zero-region results and withdraw approval after every region change.
3. Overview: prominent payable amount, due date, payment status, meaningful KPI hierarchy and useful insights.
4. Bill details: improve the six tabs' hierarchy and presentation. Use simple CSS bars for charge shares where appropriate, without adding calculations.
5. Ask: conversational `st.chat_message` / `st.chat_input` interface, suggested questions from existing question text, 500-character limit, and a clear text-only/no-image notice. Preserve validated-data-only free-form answering.
6. Batch: live per-bill progress, clear success/failure states, verification checklist and download actions.

**Fix the functional findings**
- F1/F2: scope failures by operation/page so an Ask error cannot appear as an extraction or batch failure.
- F3: show progress before each bill starts, with clear run-state feedback. Do not introduce background workers or unnecessary complexity.
- F4: replace fixed five-column KPI layout with responsive grid styling.
- F5: remove the default red primary-action appearance.
- F6: avoid repeating the full detection-limitations text.
- F7: add a focused test proving free-form question text is not stored in interaction logs.

Also style sidebar navigation and improve empty, loading, blocked and error states.

**Constraints**
- Preserve existing backend contracts, extraction prompt, schema, redaction logic, CSV output and privacy controls.
- No original-image display. No image or extracted-value transmission outside the approved existing pipeline.
- No model requests during implementation or tests.
- Use synthetic fixtures and fake clients only.
- Keep the existing architecture and avoid unnecessary components or abstractions.

**Validation**
Run full pytest, Ruff, format check, strict mypy, ground-truth validation and trajectory validation. Add focused tests for all changed behavior. Update the manual UI checklist for browser screenshots, keyboard navigation and responsive widths.

Do not inspect challenge images/previews, read `.env`, stage, commit or push. Do not mark Stage 18 trajectory rows reviewed on my behalf. Report changed files, test results, remaining manual checks and exact Git status.
~~~~
