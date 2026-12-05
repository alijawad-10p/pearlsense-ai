# Outcome: stage 18, Streamlit UI (agent-written summary, updated as work progresses)

- Tool: Claude Code (VS Code extension)
- Source: written by the coding agent after the work; it is a summary, not a verbatim record. The instructions are in `prompt.md`.
- Review status: not yet reviewed
- Internal gates: SPEC stage 9a (UI foundation, done below, awaiting Ali's review) then SPEC stage 9b (screens, not started). Both stay inside this one Stage 18 record (Ali's decision).
- **No Gemini request was made. `.env` was not read. No bill image, preview or OCR text was opened.** The app was started once headless (`streamlit run`, port 8765) to confirm it boots (health and root returned 200, no error in the log); no page was rendered in a browser.

## Entry 1, 2026-12-05: planning

Plan only (no implementation file). Eight questions were put to Ali; his answers are in `prompt.md`, follow-up 1.

## Entry 2, 2026-12-05: SPEC stage 9a, foundation and app shell

### Backend integrations verified before implementing (read-only, for stage 9b)

- `redaction.propose(image, sha, existing=None) -> Entry` runs local detection and raises `RedactionError` on failure (nothing produced); it refuses an approved entry. `correct(entry, add=, remove=)` returns an **unreviewed** entry, so a region change withdraws approval. `approve_session(entry, shown: PreviewImage)` needs the `PreviewImage` whose `regions_sha256` equals the entry's region set, labels the reviewer "session user", and `save_config` refuses it, so it cannot reach the committed registry.
- `pipeline.process_bill(source, bill_id, *, extractor, config, run_id, use_cache)` loads the image, calls `redaction.redact` (gate) and then `extractor.extract`; it raises `ImageError`, `RedactionError`, `ModelError`, `ExtractionError`. The registry key must match `^[A-Za-z0-9_\-]{1,64}$`, so an upload needs a generated safe ID. `checks.expected_provider(bill_id)` returns `None` for names without a challenge prefix, which `process_bill` handles (no provider cross-check).
- `process_folder(...)` already takes a `progress(number, total, result)` callback and never writes CSVs. `exporter.publish_outputs(templates, results, out_dir)` writes both files to temporaries, verifies, then publishes into `out_dir` (it does not call `retire_stale`), so pointing it at a temporary directory cannot touch `output/`. `exporter.verify_outputs` re-verifies. `run_batch.main` has no progress hook and writes `logs/runs/<id>/report.json`, so the UI will compose `process_folder` + `read_templates` + `publish_outputs` + `build_report` in a temp directory instead.
- Navigation without re-extraction: the shell stores nothing yet; stage 9b keeps the `BillResult` in `st.session_state` and only the Extract button calls `process_bill`.
- Gap found: `gemini_client` / settings are loaded from `.env` by `config`; the shell therefore reads only the `MODEL_NAME` environment variable for its chip and never loads `.env`. Stage 9b needs a rule for building the client when the user clicks Extract.

### Decisions (Ali's, from the follow-up)

Use only SPEC tokens (no site fetch); system sans-serif, no web font; real Gemini only when the user triggers it, no automatic call, cache behaviour unchanged; batch outputs in a temp directory with downloads, never `output/`; no sample-bill picker; no invented logo or wordmark; screenshots with empty or mocked states only.

### Implementation decisions

- **No colour is guessed.** SPEC §15.1 names the tokens but gives no value for any colour except white. `theme.COLOR_VALUES` holds `None` for each (reported by `theme.unresolved()`, 18 required tokens); they are not written to the page, `config.toml` or `styles.css`, and `styles.css` uses `var(--ps-*)` with no fallback colour. Result: the shell is structurally complete but visually default-colour until Ali supplies values. See `eval/ui/brand-reference.md`.
- **Header wordmark.** Text "PearlSense AI" only; no SVG and no `assets/pearlsense-wordmark.svg` (Ali: do not invent a logo or wordmark).
- **Stylesheet emitted every run.** SPEC says "once per session", but Streamlit drops elements a run does not emit again, so `theme.inject()` emits the single `<style>` element on every script run from one call site.
- **Pages are callables in `app.py`** registered with `st.navigation` (supported by the pinned 1.68.0). `main()` runs under `if __name__ == "__main__"` so tests can call a page function directly with `AppTest.from_string`.
- **Shadow opacity** (6% and 8%) is my choice within the SPEC's "low opacity"; flagged for confirmation.
- **Chart** (`consumption_chart`) builds from a plain dict, not pandas (no pandas stubs, no new dependency) and raises `ThemeError` if a colour token has no value.
- No new dependency. Streamlit stays pinned at 1.68.0.

### Changed files (all new, uncommitted)

`source/theme.py`, `source/components.py`, `source/app.py`, `source/assets/styles.css`, `source/.streamlit/config.toml`, `source/eval/ui/brand-reference.md`, `source/eval/ui/README.md`, `source/tests/test_theme.py`, `source/tests/test_components.py`, `source/tests/test_app_shell.py`, and this record plus `prompt.md` and the INDEX rows. Nothing else changed: the extraction prompts, ground truth, scoring, the Stage 17 freeform code, `output/*.csv` and both `.stale` files are untouched (hashes below).

### Tests and results

- 48 new tests (components 26, theme 12, app shell 10): escaping of every builder, one-line HTML, verbatim §15.6 wording, status never colour-only, stepper order and states, table alignment, PKR and month formats, chart from tokens, scale values, CSS `:root` mirrors the registry, CSS uses only defined variables, no fallback colour, no web font, no gradient, one `data-testid` block, contrast calculator against WCAG reference values, unresolved pairs never passed, the four empty states, chips, fail-closed registry chip, and a test that starting and navigating never call `process_bill`, `process_folder`, `imaging.load_image` or `Extractor.extract`.
- Full suite: 951 passed. `ruff check`, `ruff format --check` and strict `mypy` (59 files) clean. `ground_truth.py --validate`: 5 of 5 valid. `output/level2.csv` SHA-256 still `d853bf35...`; stale files still `4908a12c...` and `bf8f7f50...`.

### Remaining specification gaps (need Ali)

1. **Colour values.** None of the 18 required colour tokens has a value; the live-site step in §15.1 was waived. Supply the values or a source. Until then contrast (§15.7) and acceptance criteria §15.9 items 1, 2 and 4 cannot be met.
2. **Shadow opacity** confirmation (6% and 8%).
3. **Spec deviations from Ali's decisions**, to note in the SPEC: no sample-bill picker (§15.4 screen 1), text-only header (`assets/pearlsense-wordmark.svg` in the §6 tree is not created), system font stack instead of the site's fonts.
4. **Model chip source** and how stage 9b builds the Gemini client on an explicit Extract click without the shell reading `.env`.
5. Not verified: the look in a real browser, `data-testid` selectors beyond their presence in the pinned bundle, and the 4-width responsive checks (manual list in `eval/ui/README.md`).

## Entry 3, 2026-12-05: brand colour research from 10pearls.com (follow-up 2): blocked, nothing extracted

The follow-up (see `prompt.md`, follow-up 2) authorizes fetching https://10pearls.com/ into a scratch directory outside the repository. **The live site could not be retrieved, so no colour, font or stylesheet value was obtained and none is recorded.** No implementation file, token, `brand-reference.md` or `theme.py` was changed in this entry; every colour token remains `UNVERIFIED`.

Attempts, all on 2026-12-05 (scratch folder `/private/tmp/claude-502/s/304018901624/scratchpad/site`, outside the repository, holding no downloaded file):

| # | Method | Result |
|---|---|---|
| 1 | `curl` (LibreSSL) to `https://10pearls.com/` and `https://www.10pearls.com/`, with a browser User-Agent, also forced HTTP/1.1 and TLS 1.2 | TLS handshake reset (`SSL_ERROR_SYSCALL`, curl exit 35) |
| 2 | Python `urllib` to `https://10pearls.com/` | `UNEXPECTED_EOF_WHILE_READING` |
| 3 | `curl` to `https://10pearls.com/` with the sandbox disabled for that one command | same reset |
| 4 | `http://10pearls.com/` (port 80) | no response (curl exit code 000 after the 15 s limit) |
| 5 | The `web-fetch` subagent (a separate fetch path) | "Socket is closed", twice |

Diagnostics: other sites load from the same machine (`https://www.google.com`, `https://example.com`, `archive.org` returned HTTP 200), so general network access works. `dig +short 10pearls.com` returns `100.64.1.4`, an address in the carrier-grade NAT range 100.64.0.0/10 that is not a public web address. That suggests a local network or DNS filter is intercepting this one host, but the cause was not confirmed. I did not try to bypass it (no alternative DNS, proxy or VPN).

Not done, and why: no Wayback or other third-party copy was used, because that would not be the live site and §15.1 requires the live CSS with a source URL and date. The CSS custom properties, component styles, fonts and their sources, the 18-token mapping and the contrast results of the follow-up could not be produced.

Options put to Ali: (a) run the same download from a network that reaches the site and hand over the HTML and CSS, or paste the `<head>` and stylesheet URLs; (b) read computed styles in browser DevTools for the elements §15.1 lists; (c) approve an archived copy of the site as an explicitly non-live source, recorded as such.

## Entry 4, 2026-12-05: brand inspection through a browser (follow-up 3): no browser integration available, nothing extracted

The follow-up (see `prompt.md`, follow-up 3) asks for the 10pearls.com inspection to be done in a browser with DevTools. **No browser or DevTools integration exists in this session, so the site was not opened, no computed style was read and no value is recorded.** All colour tokens stay `UNVERIFIED`. No implementation file, `theme.py` or `brand-reference.md` was changed.

What was checked (2026-12-05): tool searches for the Chrome extension tools (`mcp__claude-in-chrome__*`), the desktop built-in browser tools (`mcp__Claude_Browser__*`, `mcp__remote-devices__*`) and computer use (`mcp__computer-use__*`) found no matching tool; the only connected servers offering anything related are Figma, Atlassian and artifact/docs tools, which cannot open a web page. The terminal is the only other route, and its attempts against the same host failed as recorded in Entry 3 (TLS reset; `10pearls.com` resolves to `100.64.1.4`, a carrier-grade NAT address, so a local network or DNS filter is the likely cause, unconfirmed). Per the instruction, no proxy, VPN or alternate DNS was used.

Consequently the palette, selectors, computed properties, font families and sources, the 18-token mapping and the §15.7 contrast results could not be produced. Nothing from any other source was substituted.

Ways forward put to Ali: (a) enable a browser integration for this session (for example the Claude in Chrome extension or the desktop app's built-in browser) on a network that reaches the site, then repeat this task; (b) Ali reads the computed styles in his own DevTools and pastes selector, property and value for each element in the follow-up's list, plus the stylesheet URLs and `:root` custom properties; (c) Ali saves the page and its stylesheets from a reachable network into a folder and tells me the path, and I extract from those files.

## Entry 5, 2026-12-05: Pulse reference (follow-up 4): waiting for the extracted data

Follow-up 4 names https://pulse.10pearls.com/v2/home as a valid reference and asks for a token mapping from extracted CSS variables and computed styles, but **the extraction itself was not attached** (the message says the JSON would follow). A search of the Documents, Downloads, Desktop and scratch folders for a saved copy found none. No value was mapped, no contrast was computed and no implementation file changed; all colour tokens remain `UNVERIFIED`. The mapping, the framework-default versus brand distinction, the `#2621F6` versus `#3B82F6` decision, the contrast results and any theme update will be recorded in an addendum once the data is supplied.

## Entry 6, 2026-12-05: Pulse evidence, token mapping and contrast (follow-ups 4 and 5)

Addendum; entries 1 to 5 are unchanged. Entry 2's statements that all 18 colour tokens are unset and that the header-only/no-colour shell is visually default describe the state before this entry.

**Evidence.** Ali supplied, in follow-up 5, the `:root` custom properties and the computed style of five elements from https://pulse.10pearls.com/v2/home (timestamp `2026-12-05T16:41:50.163Z`), taken in his own browser. Ali directed that Pulse be treated as a valid 10Pearls design-system reference. I did not open the site; the stylesheet URLs were not captured; the data is second-hand. The page carries Bootstrap (`--bs-*`) and PrimeReact (`--surface-*`, `--primary-*`, `--blue-*`) variables. The full table of values, sources and reasoning is in `eval/ui/brand-reference.md`.

**Mapped (5 tokens set, 4 of them new):**

| Token | Value | Evidence | Kind |
|---|---|---|---|
| `--ps-surface` | `#eff3f8` | `--surface-ground` | exact value, mapped by role |
| `--ps-surface-raised` | `#ffffff` | `--surface-card` | exact value, mapped by role |
| `--ps-border` | `#dfe7ef` | `--surface-border` | exact value, mapped by role |
| `--ps-text` | `#212529` | footer computed colour; `--bs-body-color` | exact value, mapped by role; also Bootstrap's default, so the weakest (needs Ali's confirmation) |
| `--ps-white` | `#ffffff` | unchanged | n/a |

The first three differ from the stock PrimeReact values still listed in the same `:root` (`#f8f9fa`, `#dee2e6`), which is why they were treated as the site's own theme.

**Not mapped, and why.** Both competing blues stay unmapped: `#3B82F6` is the PrimeReact primary (`--primary-color`, `--blue-500`) and `#2621F6` is Bootstrap's `--bs-primary`; no sampled element uses either as a computed colour (the button selector matched an unstyled element), so actual brand use is not established. `--ps-navy`, `--ps-navy-strong` and `--ps-accent` are therefore **UNVERIFIED**. Also unmapped: `#212121` (nav and `h2` text), the icon colour `#9a9ae2`, `#495057` and `#6c757d` (framework text greys, not seen on an element), the Bootstrap status colours (stock framework values with no tints; none derived), and the PrimeReact focus tint `#BFDBFE`. **14 required tokens remain UNVERIFIED:** navy, navy-strong, accent, text-muted, text-subtle, success (+bg), warning (+bg), danger (+bg), info (+bg), focus. `--ps-accent-2` is optional and unset.

**Font.** `"Proxima Nova", sans-serif` is the font of every sampled content element. Per Ali, Proxima Nova is a reference only; no font was downloaded or bundled. `--ps-font-family` now starts with `"Proxima Nova"` and continues with the system sans-serif stack, so it applies only where installed. Licensing of Proxima Nova is, to my understanding, commercial; not verified.

**Contrast (WCAG 2.1 AA, SPEC §15.7), computed by `theme.check_contrast()`:** body text `#212529` on page `#eff3f8` 13.84:1 pass; on card `#ffffff` 15.43:1 pass. **Card border `#dfe7ef` on white is 1.25:1 (1.12:1 on the page), a FAIL against the 3:1 required for UI boundaries.** Reported, not changed; the test records it as an expected failure. Eleven other pairs are UNVERIFIED because a token has no value. Informational: `#3B82F6` is 3.68:1 on white, so white text on it fails the 4.5:1 for normal text; `#2621F6` is 7.98:1; the stock focus tint `#BFDBFE` is 1.42:1 and would fail the focus requirement.

**Implementation changes (supported values only).** `theme.py` (four colour values, the font stack, updated comments); `assets/styles.css` (`:root` regenerated from `theme.css_variables()`; nothing else); `.streamlit/config.toml` (`backgroundColor`, `secondaryBackgroundColor`, `textColor`; `primaryColor` deliberately absent); `eval/ui/brand-reference.md` (rewritten with the evidence); `tests/test_theme.py` (the "only white is set" tests replaced by tests that pin the five evidenced values, the 14 unverified tokens, no other colour literal in the CSS or config, no `primaryColor`, the font stack with no font file, and the real contrast results including the border failure). No component, layout, `app.py` or other test changed.

**Results.** Focused theme tests 14 passed. Full suite 953 passed (components 26, theme 14, app shell 10 are the UI tests). `ruff check`, `ruff format --check` and strict `mypy` (59 files) clean; `ground_truth.py --validate` 5 of 5 valid; `output/level2.csv` and both `.stale` files unchanged (`d853bf35...`, `4908a12c...`, `bf8f7f50...`). Nothing staged, committed or pushed; Stage 9b not started.

**Open decisions for Ali.** (1) The brand primary and accent, and navy: supply an element-level computed style from the real call to action, an active nav item and a link, or choose. (2) Muted and subtle text tones. (3) Status colours and their tints: accept the Bootstrap values (with tints you choose) or supply others. (4) The focus ring colour (the PrimeReact tint fails 3:1). (5) The border contrast failure: accept for decorative card edges or choose a darker border. (6) Confirm `#212529` for body text and the shadow opacities. (7) Note in SPEC that the source was the Pulse subdomain, not 10pearls.com.

## Entry 7, 2026-12-05: SPEC stage 9a completed and validated before commit (follow-up 6)

Addendum; earlier entries are unchanged. Ali asked to finish stage 9a without further inspection of the website, keep the five evidenced colours and the 14 `UNVERIFIED` tokens, keep Proxima Nova with the system fallback, validate, and commit stage 9a (no push). No Gemini request, no `.env` read, no bill image opened.

**Audit of the stage 9a implementation against SPEC §15** (components, shell, styling, security, accessibility). Present and unchanged: all 14 components with typed signatures; four `st.navigation` destinations; header with the PearlSense AI name and model/redaction/cache chips; compact privacy notice with "Learn more" in the sidebar; `.streamlit/config.toml` base theme; one stylesheet loaded by `theme.inject()`; Streamlit overrides only by `data-testid` in one block; default menu, Deploy and status chrome hidden with the sidebar collapse control kept; escaping through `html.escape`; no inline styles, no gradients; Streamlit pinned at 1.68.0; no new dependency.

**Gaps found and fixed (three):**
1. **Focus ring.** `styles.css` used `outline: 2px solid var(--ps-focus)`. Because `--ps-focus` is `UNVERIFIED` (unset), that declaration would be invalid and would remove the visible focus ring, silently weakening the SPEC §15.7 requirement. It is now `var(--ps-focus, currentColor)`: the ring stays visible in the current text colour and takes `--ps-focus` as soon as it has a value. `currentColor` is not a brand colour and is the only fallback in the stylesheet; a test pins that.
2. **`data_table`.** The emphasized-row class was built with a `chr(34)` workaround; replaced by a plain constant. Output is identical.
3. **Inline-style guard.** No test enforced the rule "no inline style strings". Added a test that no builder emits `style=`, `<script` or `javascript:`, and one that `app.py` holds no style string, HTML or `unsafe_allow_html`.

**Limitations documented, not weakened** (details in `eval/ui/brand-reference.md`, `eval/ui/README.md`): with `--ps-navy`, `--ps-accent`, the status colours and `--ps-focus` unset, a rule that uses one is dropped by the browser and the element falls back to inherited or default styling (for example badges and banners have no tint; the active stepper step and the primary KPI card get a currentColor border). State is still carried by text and icon, never colour alone. The card border contrast failure (1.25:1 against the 3:1 asked for UI boundaries) and all contrast pairs that involve an unset token remain reported, not changed. Keyboard focus on Streamlit's own widgets uses Streamlit's default colour until a primary colour is set. Not verified: appearance in a real browser, the four responsive widths, and `data-testid` selectors beyond their presence in the pinned bundle (manual list in `eval/ui/README.md`).

**Files in the stage 9a checkpoint.** `source/theme.py`, `source/components.py`, `source/app.py`, `source/assets/styles.css`, `source/.streamlit/config.toml`, `source/eval/ui/brand-reference.md`, `source/eval/ui/README.md`, `source/tests/test_theme.py`, `source/tests/test_components.py`, `source/tests/test_app_shell.py`, `source/trajectory/coding-agent/stage-18/prompt.md`, `source/trajectory/coding-agent/stage-18/outcome.md`, `source/trajectory/INDEX.md`. In this entry only `assets/styles.css`, `components.py`, `tests/test_theme.py` and `tests/test_components.py` changed beyond Entry 6.

**Validation before the commit.** Focused UI tests: theme 15, components 28, app shell 10, all passed. Full suite 956 passed. `ruff check`, `ruff format --check` and strict `mypy` (59 files) clean. `ground_truth.py --validate` 5 of 5 valid. Trajectory check 0 errors, 2 warnings (the two new rows, pending Ali's review). `output/level2.csv` and both `.stale` files hash-identical to before; `git status` shows no modification to any tracked file other than `trajectory/INDEX.md`.

## Entry 8, 2026-12-05: stage 9a commit reference

Stage 9a was committed as `8b24969` ("feat: add Streamlit UI foundation and app shell (stage 9a)", 13 files, nothing pushed). The staged tree passed the three UI test files when exported to a clean directory (53 passed). The INDEX rows `ca-18-p` and `ca-18-o` now name `8b24969`; this addendum and that INDEX edit are recorded after the commit, so they are uncommitted in the working tree.

## Entry 9, 2026-12-05: SPEC stage 9b, the functional screens (follow-ups 7 to 9)

Addendum; earlier entries are unchanged. Instructions: `prompt.md`, follow-ups 7 (go-ahead with four decisions, interrupted before any action), 8 (a read-only status report; no file changed) and 9 (this implementation). Two housekeeping facts, recorded without embellishment: (a) the stage 9a hash-reference edits (`INDEX.md` rows `ca-18-p` and `ca-18-o` now naming `8b24969`, and Entry 8 above) are **still uncommitted**; the housekeeping commit was not made, as instructed; (b) nothing in this entry is committed, staged or pushed. No Gemini request was made, `.env` was not read, no challenge image, preview or OCR text was opened; every test uses synthetic 80x60 images, fake extractors and fake clients, and an autouse fixture makes any call to the real settings loader, the registry loader or OCR fail the test.

**Backend interfaces checked before coding** (no backend file changed): `process_bill(source: Path, bill_id, *, extractor, config, run_id, use_cache)` re-reads the file and calls `redaction.redact`, so the in-memory `RedactionConfig` must hold the approved entry under a safe ID and the temporary file must hold the same bytes; `imaging.load_image` takes a `Path`; `redaction.correct` returns an unreviewed entry; `approve_session` needs the exact `PreviewImage` shown; `process_folder` has a `progress` callback and writes no CSV; `exporter.publish_outputs` writes only into the folder given and does not retire anything (the command line's `retire_stale` is a separate call the UI never makes); `load_settings()` is where `.env` is loaded; `answer_freeform` takes a `GeminiClient`.

**Completed workflows** (all behind explicit buttons; load and navigation make no request):
- *Dashboard:* upload (PNG/JPEG) with the SPEC §15.6 limits text and privacy notice; local detection; masked preview with the region table, grid toggle, remove-by-number, add-by-coordinates with a reason; Approve and continue; Extract (disabled until approved); live stepper; blocked, error and awaiting-review states; "Recent in this session"; overview (success or warning banner, provider banners, five KPI cards, checks chip, cache chip, late-payment tiers table).
- *Bill details:* six tabs (Charges and taxes with printed totals emphasized, Readings, Consumption history chart and table, Fuel adjustment, Checks, Level 1 JSON in a code block).
- *Ask about this bill:* the 12 standard questions (text from the organizer template) as answer cards with the source and estimate badges; a free-form box (500-character limit) answered by `answer_freeform` from the validated bill data only; the session history; escaped rendering.
- *Batch results:* folder form (bills default `Challenge - 001/test/bills` only if it exists), validation before any processing, per-bill progress, results table, verification summary, review banner, two download buttons, temporary location shown.

**Implementation decisions.**
1. `ui_flow.py` (no Streamlit import) holds the `Session` object, upload lifecycle, region correction, approval, `extract`, `ask`, `run_batch`, `error_view` and `stepper_states`; it calls the existing functions and implements no extraction, redaction, calculation, answer or export logic. Settings loader, extractor factory, client factory, registry loader and required row counts are looked up at call time (default `None`), so tests can patch them and the real `load_settings()` is reached only from a user action.
2. An upload is held as bytes in the session. A temporary file exists only while it is decoded and while `process_bill` runs, inside a `TemporaryDirectory`, so it is removed on success and on failure; a retry after a failed extraction needs no re-upload or re-approval. A successful extraction and "Remove this image" bump the file-widget key so no copy of the original lingers in the widget. The internal bill ID (`UPLOAD_` plus 16 hex characters) is generated, excluded from `repr`, and never displayed; the recent list reads "Bill N: provider, month".
3. Approval is `redaction.approve_session` on the exact previewed region set; any add or remove goes through `redaction.correct` and so withdraws it; an invalid box is refused with the state unchanged; zero regions still require the explicit step. Session approval cannot be saved (`save_config` refuses it; tested).
4. Free-form: a separate client (`GeminiClient(settings, InteractionLog(secrets=[key]))`), built only after the question passes the empty and 500-character checks and the bill exists; `Extractor` is untouched. The text-only request is asserted in a test.
5. Model chip: "Model: configured on first request" until `extract`, `ask` or `run_batch` loads settings, then the real model name.
6. Batch: `validate_batch_inputs` (folders exist, `read_templates`, `check_shape`, every named image present) then `process_folder` with the committed registry, `publish_outputs` into a `tempfile` directory, `exit_code`, and the CSVs read back as bytes; the directory is then removed. `build_report` and `report.json` are not used (they belong to the command line). Bills whose committed registry entry is not approved fail per bill, as on the command line.
7. Late-payment information uses `data_table` (no timeline component, per Ali); no original-image toggle; no sample-bill picker.
8. Small component additions, needed because `app.py` must hold no HTML: `badge_row`, `render_into` (writes to a placeholder) and `format_date`. Deprecated `use_container_width` was replaced by `width="stretch"`.

**Deviations and limitations (stated, not hidden).**
- *Type badges in the charges tables* are plain text (`data_table` escapes every cell); the provider KPI is a card with the tariff as its hint rather than a badge; the history chart is replaced by an "Chart unavailable" banner plus the table whenever `--ps-navy` or `--ps-accent` is UNVERIFIED (currently always), so the chart code path is covered only by the unit test with a synthetic palette.
- *Two interpretations* in an answer are shown as the backend wrote them (one string); no separate layout.
- *Q&A history* records free-form questions; standard questions are shown by selection and not logged.
- *Image alt text:* Streamlit's `st.image` has no alt attribute, so "Masked bill image sent to Gemini" is the caption.
- *Output path:* the SPEC asks to show it; the page shows the temporary folder, which is deleted after the files are read, and says so.
- *Upload size:* no limit beyond Streamlit's default is set (the SPEC gives none).
- Not done or not verifiable here: screenshots (no browser available; they stay in the manual list), keyboard-only navigation, the four responsive widths, appearance in a real browser, a real Gemini extraction, question or batch run, and the UI/CSV comparison on real bills (all in `eval/ui/README.md`). The 14 UNVERIFIED colour tokens remain unset, so badges, banners and the primary KPI/active-step accents are untinted or fall back to currentColor.

**Changed files.** New: `source/ui_flow.py`, `source/tests/test_ui_flow.py` (32 tests), `source/tests/test_app_pages.py` (26 AppTest tests). Modified: `source/app.py` (the shell became the six screens), `source/components.py` (the three helpers), `source/tests/test_components.py`, `source/tests/test_app_shell.py` (chips test follows the new chip), `source/eval/ui/README.md` (manual acceptance checks), this `outcome.md`, `prompt.md` (follow-ups 7 to 9) and `INDEX.md` (the uncommitted 9a hash edit only; no new rows). Nothing else changed: no backend, prompt, schema, ground-truth, scoring, template or CSV file.

**Results.** New and updated UI tests: ui_flow 32, app pages 26, components 30, theme 15, app shell 10, all passed. Full suite **1016 passed**. `ruff check`, `ruff format --check` and strict `mypy` (62 files) clean. `ground_truth.py --validate` 5 of 5 valid. A headless `streamlit run` served health and root with HTTP 200 and no error in its log (no page was rendered in a browser). `output/level1.csv`, `output/level2.csv` and both `.stale` files are hash-identical to before (`6f0d1dac...`, `d853bf35...`, `4908a12c...`, `bf8f7f50...`); `git status` shows no change under `source/prompts`, `source/data`, `source/tests/ground_truth` or `output`.

## Entry 10, 2026-12-05: stage 9b review and redesign (follow-ups 10 and 11)

**No Gemini request was made. `.env` was not read. No bill image, preview or OCR text was opened. Nothing was staged, committed or pushed. No trajectory row was marked reviewed.**

**The review (follow-up 10, read-only).** Findings: F1 one global failure shown on three pages; F2 the stepper marked "Extract failed" because of an unrelated error; F3 a synchronous run shows no progress before a bill starts and is aborted by navigation; F4 the KPI row used a fixed five columns (cramped at 768 to 1024 px); F5 primary buttons rendered in Streamlit's default red; F6 the long detection-limits paragraph appeared twice; F7 free-form privacy (to be proven by a test). Sound and unchanged: approval withdrawal on every region change, gating before settings load, upload cleanup, escaping, batch isolation from `output/`. The two Stage 18 warnings are the INDEX rows `ca-18-p` and `ca-18-o` (`sanitized-pending-review`, empty reviewer cells): only Ali clears them, by reading `prompt.md` and `outcome.md` and setting `reviewed | Ali | <date>` on both rows and their "Review status:" lines. The 9a hash references (`8b24969`) were consistent.

**F7: the requested test cannot be written as asked, and I did not change the Stage 17 contract to make it pass.** The follow-up asked for a test proving the question text is *not* stored in interaction logs. It is stored: `gemini_client.generate_text` writes the whole rendered prompt (the question and the validated bill values) to the `rendered_prompt` field of `source/logs/llm_calls.jsonl`, as SPEC §16.3 specifies, and `test_freeform.py` already asserts it ("local log only"). That log is local and git-ignored. I wrote a test that pins where the text may be instead: only in `rendered_prompt` of the one `freeform` record, in no other field and no other file under the test directory, and the log folder is git-ignored (`test_a_free_form_question_is_logged_only_in_the_local_rendered_prompt_field`). The manual checklist says the same to the person using the app. If Ali wants the question kept out of the log, that is a change to the Stage 17 contract and SPEC §16.3, and needs his decision.

**Design decisions applied (Ali, follow-up 11).** Neutral primary `#212529` with white text (the evidenced `--ps-text` and `--ps-white`; Streamlit `primaryColor`), not a brand colour. The 14 UNVERIFIED tokens stay unset and the CSS no longer references any of them except the focus ring's `currentColor` fallback (a test enforces this). One new token, `--ps-border-strong` `#7a7c7f`, **derived, not sourced**: 60% of the text colour over white (`theme._mix`), 4.19:1 on white and 3.76:1 on the page. `--ps-border` stays for decorative hairlines. `theme.CONTRAST_PAIRS` now reports the card boundary as a pass and the white-on-primary pair; all other pairs stay unresolved, none fails. No new dependency.

**What changed.**
- *Dashboard:* a landing with a dark hero (value proposition), a three-step strip, a large dashed upload target and a one-line privacy strip whose "Privacy and detection limits" `<details>` holds the full SPEC §15.6 text and detection limits once. The stepper rail shows only while a bill is under review or blocked.
- *Review:* a two-pane workspace (masked preview with the grid toggle; numbered region list with remove and add), a "N regions masked" chip, one prominent action at a time in a sticky action bar ("Approve masked preview" then "Extract bill"), a short detection reminder instead of the long text. Approval rules unchanged (explicit approval for zero regions, withdrawn by every region change).
- *Overview:* a dark summary hero (payable within due date, due date, the amount after the due date, provider, month, tariff, checks and payment chips), four KPI cards, an Insights row (after-due amount with the printed surcharge, checks, the existing calculated answer for the last three months), then the late-payment tiers.
- *Bill details:* a header row of three cards; a presentational bar per charge (`st.progress`, label punctuation escaped, every amount the printed figure); date and fuel cards; the history chart now renders in neutral colours (grey history, dark current month); checks as a pass/fail list.
- *Ask:* `st.chat_message` and `st.chat_input` (500 characters), four suggested standard questions (Q4, Q2, Q9, Q12) plus the other eight under an expander, standard answers added to the conversation without a model request, a "Text only, no image" note, answers and questions rendered as escaped text.
- *Batch:* a "keep this page open" note, a live queue (the next bill is "Reading now" before it starts), a progress bar, then Bills read / Need review / Failed cards, a verification checklist, two download buttons, the results table.
- *Failures are scoped* (`Session.failures` by `upload`, `extract`, `ask`, `batch`): an Ask error cannot appear on the Dashboard or Batch, an extraction error cannot appear on Ask or Batch, and the stepper marks Extract failed only for an extraction failure. `run_batch` gained an optional `plan` callback that announces the bill list before the first bill.
- Sidebar navigation, the dropzone, tabs, chat, expanders and buttons are styled through `data-testid` selectors in the one "Streamlit internals" block. Empty, blocked and error states have their own treatment (dashed card with an icon; inverted banner and a different icon for a blocked gate).

**Deviations and limits (stated, not hidden).**
- The hero amount stays at the SPEC's 32 px; no larger display size was added.
- Without semantic colours, state is told apart by icon, border style, fill and text; secondary text colour stays unavailable, so hierarchy uses size, weight and capitals.
- `--ps-border-strong` is outside the SPEC token list: it is Ali's requested 3:1 boundary, derived from evidenced colours. The SPEC should list it if Ali accepts it.
- A run is still synchronous: leaving the page mid-run stops it (the page now says so). No background worker was added.
- I could not look at the app in a browser. Everything that depends on Streamlit's own markup (the sidebar link, dropzone, tab, chat and action-bar rules, the sticky bar, the dark primary buttons, the stepper scroll) is untested visually and is on the manual checklist, together with screenshots, keyboard navigation, the four widths (1440, 1024, 768, 390) and real Gemini runs.

**Changed files.** Modified: `source/app.py` (rewritten pages), `source/components.py` (hero, steps strip, summary hero, card grid, region list, checklist, queue, answer and message text, privacy strip, plain-markdown escape, blocked error state; `answer_card` replaced by `answer_text`), `source/ui_flow.py` (scoped failures, `ask_standard`, `plan`, `charge_shares`; untracked as before), `source/theme.py`, `source/assets/styles.css`, `source/.streamlit/config.toml`, `source/eval/ui/README.md`, `source/eval/ui/brand-reference.md`, the five UI test files, `prompt.md`, this file. No backend module, prompt, schema, ground truth, template or CSV changed.

**Results.** Full suite **1048 passed** (ui_flow 40, app pages 34, components 44, theme 17, app shell 10). `ruff check`, `ruff format --check` and strict `mypy` (62 files) clean. `ground_truth.py --validate` 5 of 5. `export_trajectory.py check`: 0 errors, 2 warnings (the two INDEX rows awaiting Ali's review). Hashes unchanged: level2 `d853bf35`, level1 `6f0d1dac`, `.stale` `4908a12c` and `bf8f7f50`.
