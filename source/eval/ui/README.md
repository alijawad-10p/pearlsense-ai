# UI manual QA checklist

Stages 9a (foundation and shell), 9b (functional screens) and 09d (the owner-approved design handoff, 2026-12-06). **Review status: not yet reviewed.**
Run the app with `cd source && .venv/bin/python -m streamlit run app.py`.

Rules while checking: use a bill you are willing to review yourself; no agent inspects bill images, previews or
OCR text (SPEC §3). Screenshots use empty states or mocked data only, never a bill image (Ali, 2026-12-05).
A real extraction, question or batch run sends masked images or validated text to Gemini and needs a configured
`source/.env`; nothing is sent on page load or navigation.

## Shell

- [ ] The page opens on the Decode a bill landing: the PearlSense AI name (text only), three status chips, a dark hero
      with the value proposition, a three-step "How it works" strip and a large dashed upload target. The model chip
      reads "Model: configured on first request" until you extract, ask or run a batch, then the model name.
- [ ] Sidebar lists Decode a bill, Results, Batch; the current page is a dark pill with
      white text; the compact privacy notice is in the sidebar footer and "Learn more" opens the full SPEC §15.6 wording.
- [ ] Primary buttons are dark (`#212529`) with white text, never red. This is a neutral primary, not a brand colour.
- [ ] Card, table, chat and sidebar boundaries are visible against the page (border colour `#7a7c7f`, 3:1 or more).
- [ ] Streamlit's menu, Deploy button and status widget are hidden; the sidebar collapse control remains.
- [ ] Startup and every navigation click make no request (the log folder gains no interaction record).

## Decode a bill: upload, review, approval, extraction

- [ ] Under the upload target one calm line says images are masked on this computer. "Privacy and detection limits"
      is collapsed; opening it shows the full SPEC §15.6 notice and the detection limits, once. Only PNG and JPEG
      are offered.
- [ ] Uploading runs local detection, then shows a two-pane workspace: the masked preview (with the grid toggle) on
      the left, the numbered region list with remove and add controls on the right, a "N regions masked" chip, the
      "Awaiting your review" banner and the stepper at Review. The original image is never shown. There is no
      sample-bill picker. The short detection reminder appears here; the long text does not.
- [ ] The action bar below the panes stays visible while you scroll (sticky) and has one dark primary action at a time:
      "Approve masked preview" first, then "Extract bill".
- [ ] Extract is disabled until you choose Approve masked preview. Zero detected regions still need that approval.
- [ ] Adding a region by coordinates, removing a region, or an invalid box: any valid change withdraws the approval
      (Extract disabled again, Approve enabled); an invalid box shows a warning and keeps the approval.
- [ ] With text recognition unavailable (for example Tesseract not installed): a blocked state with no Extract,
      no Approve and no override.
- [ ] Extract with `.env` missing or the key unset shows "Configuration is incomplete" and sends nothing.
- [ ] While extracting: the stepper marks Extract in progress and a "Reading your bill" note says to keep the page open.
- [ ] After extraction: a dark summary hero shows the payable amount, due date, the amount after the due date,
      provider, month, tariff, the checks chip and a payment chip; then four KPI cards, an Insights row (after-due
      amount with surcharge, checks, last three months), provider banners and the late-payment tiers table.
      "Remove this image" leaves no bill data on screen.
- [ ] An error on Ask or Batch never appears on the Decode a bill, and an extraction error never appears on Ask or Batch.
- [ ] No temporary file named `pearlsense-*` remains in the system temporary folder afterwards.

## Results (Overview, Questions, Checks tabs)

- [ ] A header row of three cards (provider, bill month, payable) sits above six tabs: Charges and taxes (a bar per
      charge, then the printed tables with totals emphasized), Readings (date cards), Consumption history (grey bars
      for history, dark bar for this bill, plus the table), Fuel adjustment (cards), Checks (a pass/fail list), Level 1
      JSON with the copy icon. The bars are presentational only; every amount is the printed figure.
- [ ] **UI/CSV consistency:** for one bill, the Level 1 JSON, the amounts and the 12 standard answers equal the
      matching rows of the CSVs the batch runner writes for the same bill (same `BillResult`).
- [ ] Four suggested questions sit above the conversation; "More standard questions" holds the other eight. Clicking
      one adds the question and a "Calculated from the bill" answer (an Estimate badge where it is one) as chat
      messages, with no model request.
- [ ] A "Text only" note says the question and validated bill values are sent as text and no image is sent.
- [ ] Free-form: the chat box at the bottom stops at 500 characters; the answer is "Model-written", shown as plain
      text (try a question that makes the model emit `<b>` or `<script>`: it must appear as text); the conversation
      keeps the session's questions; a quota or key error shows an error state on this page only.
- [ ] Privacy note: a free-form question and the validated bill values are written to the local, git-ignored
      `source/logs/llm_calls.jsonl` (the rendered prompt, SPEC §16.3). They are not stored anywhere else.

## Batch

- [ ] The bills folder defaults to `Challenge - 001/test/bills` only when that folder exists; otherwise it is empty.
      An empty, missing or incomplete folder shows an error before anything is processed.
- [ ] Generate CSVs shows a "Reading the bills" note and a live list: the first bill is "Reading now" and the rest
      "Queued" before anything finishes; after each bill it is "Read", "Needs review" or "Failed" and the next one
      is "Reading now". A progress bar counts bills read. The live list disappears when the results appear.
- [ ] Results: Bills read / Need review / Failed cards, a verification checklist (rows 10 of 10 and 120 of 120, order
      and cells, every bill cross-checked with the exit code), two dark download buttons, the results table, a
      warning banner for bills to review.
- [ ] The files are generated in a temporary folder; `output/level1.csv` and `output/level2.csv` are unchanged
      (compare `git status` and the file hashes before and after).
- [ ] Leaving the page and returning keeps the last batch results.

## Stage 09d: design handoff (2026-12-06)

Source: `eval/ui/design-handoff/` (tokens) and the handoff recorded in `trajectory/coding-agent/stage-09d/prompt.md`.
Start the app from `source/` so Streamlit reads `.streamlit/config.toml`.

- [ ] Sidebar is amethyst: bolt tile and "PearlSense AI" at the top, four 44px items with Material icons, the active
      item on `#2b2c88`, and at the bottom a "Masking on" dot with words and one "Privacy & how it works" link.
- [ ] Every page has the title (and one line) on the left and one status pill on the right; the pill turns amber when
      redaction is not fully reviewed.
- [ ] Decode a bill: amethyst hero ("Read any electricity bill in seconds."), KE/LESCO/IESCO chips, "Upload a bill" and
      "Try a sample bill" scroll to the drop zone and the samples (links, no script); drop zone (about two thirds) next
      to the privacy card (one third), with the one privacy statement and its expander unchanged.
- [ ] The drop zone says 10MB and hovers to the soft tint. A file over 10 MB is refused (Streamlit and the code check).
- [ ] Sample cards (one per provider, from the local training bills) show an abstract block, never an image. "Preview
      masked bill" opens the normal masked preview; Extract stays locked until you approve (also with zero regions).
- [ ] Four dashed skeleton cards (Payable, Units, Due date, Checks) under "What you'll get".
- [ ] Extract shows a status box with Masking, Extracting, Validating, Answering turning green, then a "Bill decoded"
      toast. A failure shows the danger style with one reason. Masking and Extracting are real boundaries; Validating
      and Answering finish together because the pipeline has no hooks.
- [ ] Results: "Bill decoded" strip with four checks, then four sticky tabs (Overview, Level 1 JSON, Checks,
      History). **Scroll each tab: the tab bar stays under the header at 1440, 1024, 768 and 390 px, with no jump.**
- [ ] Overview: four KPI tiles (blue, teal, amber, teal), units chart with month/units/amount tooltip and bar hover,
      Charges card, then the printed tables. History: the history table, registers and fuel adjustment.
- [ ] Level 1 JSON: the code block with its copy icon, plus "Download Level 1 JSON".
- [ ] Results, Questions tab: 12 chips in two rows of six ("Q1 · label", blue, teal, amber by group); a click asks that question; the
      free-form box stays in the local log only.
- [ ] Batch: relative paths only, "N bills found · N reviewed" before running, no `/Users/...` anywhere in the UI.
- [ ] Reduced motion (OS setting): card lift, chip lift, the answer fade and transitions are off.
- [ ] Keyboard: Tab shows a 2px primary line inside the 3px halo on sidebar items, tabs, chips, cards, buttons and the
      drop zone (white line on the sidebar); everything works without hover.

## Keyboard, responsive and visual review

- [ ] Tab reaches every control in a sensible order with a visible focus ring (see the 09d line above).
- [ ] At 1440, 1024, 768 and 390 px: no horizontal page scroll; KPI and insight cards wrap by width (no cramped
      five-up row at 768 px); the review panes stack at 390 px; the stepper scrolls sideways inside its row; tables
      scroll inside their card; the sidebar collapses on narrow screens.
- [ ] Visual review against `brand-reference.md` and the handoff: only the handoff tokens are in use; badges and
      banners tell state apart by icon, border and text, not by colour; no gradient, no coloured left-border cards,
      no emoji.
- [ ] Check that Streamlit's own widgets (sidebar links, dropzone, tabs, chat, progress, buttons, borders) look
      right: the CSS reaches them through `data-testid` attributes, which can change between Streamlit versions.
- [ ] Screenshots (1440 px: Decode a bill empty, review with a mocked image, overview, Results, Ask, Batch, the
      blocked state, one error state; 390 px: Decode a bill) are taken from empty states or mocked data and stored in
      `screenshots/`. Only Ali inspects any screenshot that contains a bill image.

## Stage 09e manual checks

- [ ] Nothing grey or animated stands in for content anywhere (no skeleton bars, no shimmer or pulse).
- [ ] Decode a bill "What you'll get": four static cards with a solid border.
- [ ] Results, its Questions tab and Batch: one centred empty card; the buttons are real buttons of equal height.
- [ ] Sidebar: the logo and the collapse chevron share a row; the hover row differs from the active row; the
      "Masking on" dot and the shield icon share one column and one left edge.
- [ ] Drop zone: icon, "Drag a bill image here", the size hint, then "Browse files"; hover tints it.
- [ ] Results, Questions tab: choose a pill, it stays selected; Tab shows the focus ring on pills and sample cards.
- [ ] Narrow screens: the header pill wraps under the title on the Decode a bill at 390 px (it fits on one row at
      560 px and wider).

## Stage 09f manual checks (review page)

- [ ] Drag a box on the masked preview with a mouse and with a trackpad; "Mask this area" adds it, "Clear selection"
      removes the outline, and Approve stays disabled while a box is selected.
- [ ] Hover or Tab to a row in "Masked areas": the matching box is outlined on the preview (first 16 rows).
- [ ] Keyboard only: open "Enter exact coordinates (advanced)", add a region, approve, extract.
- [ ] The stepper at 1440 px (six columns) and at 768 px or less ("Step 3 of 6 · Review" and a bar).
- [ ] On a real bill: the preview keeps its shape (no stretching) at several window widths.

## Stage 10b manual checks (errors)

- [ ] With a real daily-limit error (or after the free limit is used): the callout says when it resets in your zone, no
      retry button, and the masked bill and approval are still there.
- [ ] A per-minute limit: the "Try again" button counts down, then works and extracts without a new approval.
- [ ] A wrong key in `.env`: "Gemini key not accepted", no retry button.
- [ ] No icon name ("error", "check") appears as text anywhere, including the expanders and the extraction progress.
- [ ] The status pill shows your model, for example "Gemini gemini-3.5-flash-lite · free tier · masking on".

## Stage 10c manual checks (batch results)

- [ ] After a batch: the verification list is one bordered card at the content's left edge, one thin line between rows,
      each row with a check icon, title and detail, and a Pass or Fail badge with space to its right.
- [ ] Need review is tinted amber only when above 0, Failed red only when above 0 (blue otherwise).
- [ ] A bill with flags shows a "N flags" badge; clicking it lists the check IDs and names. A bill with none shows a dash.

## Stage 10d manual checks (navigation, minimal errors, batch results)

- [ ] The sidebar lists Decode a bill, Results and Batch (Privacy stays a link at the bottom). There is no Ask page.
- [ ] Opening `/ask` or `/bill-details` lands on Results.
- [ ] Decode a bill shows no results. After Extract it opens Results with the bill header, the KPI row and five tabs.
- [ ] Questions (a Results tab) works as the old Ask page did; with no bill, Results shows the empty state.
- [ ] A failure shows a title and one sentence only, red icon and title, grey body, no "Technical details".
- [ ] After a daily-limit or key error the Extract button, the questions and Generate CSVs are off with a line saying when.
- [ ] Batch results: padded verification card with the downloads in its footer; four-column table; "N of N from cache".
- [ ] Scrolling a long page: nothing is clipped under an empty top band, and the sidebar toggle is still reachable.

## Stage 10e (consolidated fixes, 2026-12-06). Review status: not yet reviewed.

- [ ] Startup with `MODEL_NAME` set to a name outside the four allowed models refuses to run and names the allowed list.
- [ ] Results title reads "{Provider} bill · {Month Year}". A credit bill never shows a leading minus: "PKR 2,500.00 credit"
      in text, and the Payable card reads "Nothing to pay" with a green tint. The CSV and Level 1 JSON stay signed.
- [ ] Units card: a net-metering bill without printed units reads "Net metering · see History", otherwise "Not printed".
- [ ] Checks tab: one plain name and one plain result per row, raw text in the tooltip, not-applicable checks inside a
      collapsed "Not applicable" expander.
- [ ] Questions tab: one muted "Text only" caption (no banner); answers have no list markers; avatars use the palette.
- [ ] Batch: both folder boxes are disabled with the "Fixed to the challenge test set" tooltip and keep their values after a
      run. The progress list during a run looks like the verification card (padded, aligned, badges off the edge).
      "Need review" counts bills with a flag or a mismatch and its note reads "{n} flagged · {m} mismatched".
- [ ] Level 2 wording on a real run: Q4 starts "By {due}: pay PKR ..., no surcharge"; Q3 has no repeated lines; Q12 has no
      empty components sentence; one excluded month reads "it is"; decimals always show two places.

