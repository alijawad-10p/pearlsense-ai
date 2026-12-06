# PearlSense AI — Engineering Specification

**Project:** PearlSense AI, the entry for 10Pearls App Challenge 001 (Utility Bill Decoder)
**Owner:** Ali Jawad
**Specification version:** 1.3 (5 December 2026; the decisions of 5 December are applied, see the Change log)
**Submission deadline:** Sunday 6 December 2026, 11:59 PM PKT
**Status:** Authoritative. Where this document and any other note disagree, this document wins. Changes need Ali's approval (§21.5).

Keywords: **MUST** / **MUST NOT** are mandatory. **SHOULD** is a strong default; deviating from it needs a stated reason in the commit message. Section references like "guide §5.2" refer to the official *AI App Challenge — Participant Guide*.

---

## 1. Objective

Build an AI-powered application that reads Pakistani electricity bills (K-Electric, LESCO, IESCO) from images, extracts non-identifying billing details, and answers customer questions about each bill. The deliverables are:

1. **Level 1**: one JSON object per test bill in `output/level1.csv`.
2. **Level 2**: answers to 12 fixed questions per test bill in `output/level2.csv`.
3. **The app**: a Streamlit UI to upload a bill, view the extracted details, ask questions, and generate both CSVs from a folder of bills.

The batch command and the UI MUST use the same extraction, validation and answering code.

Engineering priorities, in order: correctness, extraction accuracy and traceability, deterministic business logic, privacy and security, robust failure handling, reproducibility, automated test coverage, clean and explainable code, a **polished, premium user interface** (§15) with a reliable demo, and a **complete, reviewable record of AI-assisted development** (§16).

Production quality means correct, tested, defensible and well designed. It doesn't mean more layers. UI polish never takes priority over correct numbers: the guide states that polish doesn't make up for wrong numbers.

---

## 2. Challenge requirements (from the participant guide)

### 2.1 Data

- 5 training bills (no answers provided): `IESCO_0004.jpg`, `KESC_0004.png`, `KESC_0008.png`, `LESCO_0005.png`, `LESCO_0006.png`.
- 10 test bills (scored): `IESCO_0002.jpg`, `IESCO_0003.png`, `IESCO_0005.png`, `KESC_0002.png`, `KESC_0003.png`, `KESC_0005.png`, `KESC_0006.png`, `LESCO_0001.png`, `LESCO_0002.png`, `LESCO_0008.png`.
- Templates: `test/csv/level1.csv` (`bill_id,json`; 10 rows, json empty) and `test/csv/level2.csv` (`bill_id,question_id,question,answer`; 120 rows, answer empty).
- `bill_id` is the image file name without its extension. `KESC_*` files use provider value `KE`.

### 2.2 Level 1 (guide §5)

The JSON type template, verbatim from the guide, with **18 keys in this order**:

```json
{
  "provider": "KE | LESCO | IESCO",
  "tariff": "string",
  "sanctioned_load_kw": "number",
  "bill_month": "YYYY-MM",
  "reading_date": "YYYY-MM-DD",
  "issue_date": "YYYY-MM-DD",
  "due_date": "YYYY-MM-DD",
  "previous_reading": "number",
  "current_reading": "number",
  "units_consumed": "number",
  "charges": [
    { "type": "energy | fixed | fpa | quarterly_adjustment | surcharge | meter_rent | subsidy | other",
      "amount": "number" }
  ],
  "total_charges": "number",
  "taxes": [
    { "type": "gst | electricity_duty | income_tax | municipal_tax | other_tax", "amount": "number" }
  ],
  "total_taxes": "number",
  "current_bill": "number",
  "arrears": "number",
  "payable_within_due_date": "number",
  "payable_after_due_date": "number"
}
```

Rules:

- Include every field, even when its value is null. Numeric fields are JSON numbers, not quoted strings.
- Extract values as printed. Don't recalculate, round or correct bill amounts.
- Amounts are numbers in PKR without currency labels or commas: `Rs. 19,964` → `19964`.
- Credits and subsidies are negative: `38209CR` → `-38209`.
- Dates are `YYYY-MM-DD` and the bill month is `YYYY-MM`: `22nd Sep 2026` → `2026-09-22`; `MAR 2026` → `2026-03`.
- `null` when a value is not printed, blank, covered by a grey box, or unreadable. A correct null scores as correct. Don't guess. Empty list → `[]`.
- Exclude personal identifiers: no names, addresses, CNIC, account, reference, consumer or meter numbers.

Field rules (guide §5.3):

| Field | Rule |
|---|---|
| `provider` | One of KE, LESCO or IESCO |
| `tariff` | The tariff code exactly as printed, such as `A1-R` or `A-1a(01)` |
| `sanctioned_load_kw` | Sanctioned load in kW, labelled Sanc Load, S.Load or San Load |
| `bill_month` | Billing month as `YYYY-MM` |
| `reading_date`, `issue_date`, `due_date` | Printed dates as `YYYY-MM-DD`; the due date is the last date to pay without a late surcharge |
| `previous_reading`, `current_reading` | The printed meter readings |
| `units_consumed` | Units billed for the current month, as printed |
| `charges` | One entry per line in the charges section. Skip blank lines and lines printed as 0. Keep separate entries when a type repeats. |
| `total_charges` | The printed charges subtotal, or null |
| `taxes` | One entry per line in the tax or government section, classified by section rather than name. If only a combined tax amount is printed, `[]` and the amount goes in `total_taxes`. |
| `total_taxes` | The printed tax subtotal, or null |
| `current_bill` | The printed amount for this month's bill |
| `arrears` | Previous dues carried forward; keep the printed sign; null if blank |
| `payable_within_due_date` | Amount payable by the due date |
| `payable_after_due_date` | Amount payable after the due date; if several late amounts are shown, the highest |

Charge types (guide §5.4): `energy` = cost of units used (Variable Upto … Units, Cost of Electricity, Energy Charges); `fixed` = fixed charges; `fpa` = fuel price adjustment, both FPA and FCA; `quarterly_adjustment` = QTA or Uniform Quarterly Adjustment; `surcharge` = surcharges such as Additional Surcharge (PHL) or F.C Surcharge; `meter_rent` = meter or service rent; `subsidy` = government subsidy or relief, negative; `other` = any other charge line.

Tax types: `gst` = sales tax or GST, including GST on FPA; `electricity_duty` = electricity duty (ED); `income_tax`; `municipal_tax` = municipal or local charges printed under taxes, such as KE MUCT (KMC); `other_tax` = any other tax line (extra tax, further tax, TV fee).

CSV form: each JSON object on one line inside a quoted CSV cell, with every inner quotation mark doubled:

```
bill_id,json
KESC_0008,"{""provider"":""KE"",""tariff"":""A1-R"",""sanctioned_load_kw"":3, ... }"
```

### 2.3 Level 2 (guide §6.1)

- Answer in plain English using only information on the bill. No outside tariff or rate information.
- Numbers are checked against the bill: averages, differences, counts, percentages and estimates. Use code for calculations.
- If the bill doesn't show a needed value, say so instead of guessing.
- Label estimates and explain how they were calculated.
- If a question has more than one reasonable meaning, state the one used or answer both.
- Exclude personal identifiers. Answer in English even when the bill is partly Urdu.

The guide's reference answer style (§6.2), for a KE training bill: "Taxes and duties total PKR 569.62 out of your current bill of PKR 3,430.24, or about 16.6%. The bill shows a split of 83.39% energy charges and 16.61% taxes. The tax lines are sales tax (PKR 520.21), electricity duty (PKR 29.41) and MUCT (KMC) (PKR 20.00)." The second sample counts months above 200 units over "the 12 previous months" and states that including the current month doesn't change the count.

### 2.4 The app (guide §7.1)

- Upload or select a bill image and show it on screen. Every image is masked locally and reaches the model only after the user approves the masked preview (§3, §8.5 to §8.7, decision 27).
- Show the Level 1 fields in a readable layout (summary amounts, dates, readings, charge and tax tables).
- A user types a question about the bill and gets a Level 2-style answer.
- Generate both CSVs from a folder of bills (command or button).
- Handle errors clearly (unreadable image, missing API key, model error).
- Of the stretch goals (§7.2), only the consumption-history chart is in scope, as part of §15. The rest are optional and out of scope.

### 2.5 Submission (guide §8)

```
pearlsense-ai/                 (repository root = submission root)
├── output/
│   ├── level1.csv             10 rows
│   └── level2.csv             120 rows
├── source/
│   ├── README.md
│   ├── .env.example
│   ├── docs/
│   │   ├── SPEC.md                this specification (committed; part of the trajectory)
│   │   └── IMPLEMENTATION_PROMPT.md  coding-agent prompt (committed; part of the trajectory)
│   └── …                      app and solution code
└── demo/                      optional; demo.mp4 ≤ 3 minutes, or a link in README
```

- CSVs MUST be generated from the supplied templates by the solution. Hand-edited results are rejected, and organizers may re-run the solution.
- Keep column names and row order. Don't change `bill_id`, `question_id` or `question`. UTF-8. Quote cells with a CSV library. Leave no `json` or `answer` cell empty.
- README: runtime version; dependencies with exact versions, including the Tesseract system dependency; exact commands to start the app and to run the batch; an AI usage section listing models, APIs, services and AI coding tools (write "none" for unused categories); key design decisions and known limitations.
- `.env.example`: every environment variable the code reads; real non-secret values; placeholder keys; never a real key or `.env`.
- **LLM interaction history (trajectory), AI API prompts and coding-agent prompts MUST be provided** (guide §8, "LLM Trajectory with Prompts"). §16 defines how.
- GitHub submission: the repo must be public; the last commit on the default branch (`main`) before the deadline is scored. Pushing and making the repo public need Ali's explicit approval (§20 stage 11).

### 2.6 Tools (guide §3)

- Any LLM and AI coding tool is allowed, all disclosed. The README list MUST match the code.
- Local OCR is used only to find personal information for masking (Tesseract, §8.5); extraction values never come from OCR. Prohibited: ready-made invoice or receipt extraction services (Azure prebuilt-invoice, Textract AnalyzeExpense, Mindee) and any external OCR or PII service.

### 2.7 Assessment (guide §9)

Extraction accuracy (missing and invented values count against you), answer quality, the app, engineering quality, AI design, and completeness and reproducibility.

---

## 3. Privacy gate (A5): hard restriction

This section overrides every other section.

**A5 restriction.** Challenge images contain residual personal information beyond the organizers' grey boxes:

- meter-photo overlays with reader names, timestamps, device IDs and GPS coordinates;
- handwriting;
- fragments of consumer, reference and meter numbers.

The Gemini API free tier is an unpaid service. Google's current terms (effective 23 March 2026) instruct users not to submit sensitive, confidential or personal information to unpaid services. They also state that submitted content may be used to improve Google products and may be read by human reviewers.

**Therefore no image containing residual personal information may be sent to the Gemini API.** The approved way to reduce this per image is local masking (§8): automatic local detection proposes regions, and a person reviews the masked preview and approves it or corrects it. Detection is best-effort (§8.7), so that review is the safeguard.

1. An image MAY be sent only as a masked derivative produced by `redaction.py`.
2. That derivative MUST come from an approved redaction entry (`"reviewed": true`): one whose masked preview a person has viewed and explicitly approved (§8.6). Detection only proposes an entry with `reviewed: false`. Persisted entries (the 15 challenge images) are approved by Ali; a UI upload is approved by the uploading user for that session (decision 27).
3. The original, unmasked image MUST NEVER be sent to any model API.
4. Every image sent needs an approved entry: challenge bills, training bills and UI uploads alike. Approval of the displayed masked preview IS the review step. No other confirmation, flag, setting or environment variable may bypass redaction: none may send an original, skip detection or masking, approve an image whose preview was not displayed, or approve automatically.
5. An empty entry (`"regions": []`) is allowed only after a person has seen the masked preview and confirmed nothing needs masking. Zero detections is not an approval: the user still has to confirm the preview.
6. Any missing, unapproved, mismatched or invalid entry fails closed. No API call is made. The same holds when local detection is unavailable or fails (Tesseract missing, an OCR error or a timeout): processing stops, and the system NEVER falls back to sending an unredacted image. Manual regions in the registry remain a way to produce a masked image.
7. No coding agent (including Claude Code) may write `"reviewed": true` into the committed registry, weaken a fail-closed check, add a bypass, or send a challenge image to any external model API to detect or draft masks. The application's own local detection (Tesseract, regex rules, Pillow) is not an agent and sends nothing anywhere. The application sets `reviewed` only in response to an explicit approval action by a person who was shown the masked preview.
   - **No agent inspects challenge images.** No AI assistant or coding agent (including Claude Code and Claude Web, and the coding agent's own image-reading ability) may open, view or describe a challenge image: original, masked or preview. This restriction does not cover the application's own Gemini pipeline, which is governed only by items 1 to 9 (reviewed redaction entries, masked derivatives, fail-closed checks). That includes screenshots that contain a bill image. The agent may capture such screenshots but only Ali inspects them.
   - Mask drafting is automatic and local (§8.5). Review, approval, mask correction and ground-truth drafting are manual and local, done by Ali for the challenge images. The agent supplies tooling (`redaction.py`, `pii_detect.py`, templates, validation) and works from synthetic fixtures.
   - Ali approves each challenge image after inspecting its masked preview locally (§8.6).
8. Before the first Gemini call with any bill image, Ali MUST confirm in writing that he has read the current Gemini API terms, and record the date in the README.
9. Paid Gemini use (Cloud Billing) is not used. The README and UI disclose the free tier's data use. The disclosure is for transparency only; it is not a substitute for masking or for compliance with Google's terms.

10. **Disclosure of earlier inspection.** During earlier planning, Claude Web inspected challenge bill images, including images with visible identifying details, before this gate and `redaction.py` existed. The per-bill notes in §4 come from that inspection. The exact set of images inspected cannot be reliably established from the available record. The README data-use section MUST disclose this, including that limitation. No further inspection of this kind is allowed (item 7).
11. **Upload policy (decision 27, replacing the upload limitation of decision 25).** Any PNG or JPEG bill can be processed after local detection, masking and approval of the preview. The earlier limit to the 15 pre-reviewed images is removed. The limits that replace it are the detection limitations of §8.7, which the UI (§15.4, §15.6) and the README MUST state plainly: detection is best-effort PII reduction, not guaranteed detection. An image whose detection cannot run is blocked and never sent. No bypass is added.
12. **OCR text stays in memory.** Text recognized during detection is never written to a log, cache, entry, record, export or commit, and is never sent anywhere. Entries and records keep coordinates, reasons and hashes only.
13. **Recorded exception (2026-12-05): evaluation discrepancies.** Ali explicitly authorized the coding agent to view the approved masked previews of `IESCO_0004`, `KESC_0004` and `KESC_0008`, and enlarged crops of them, only to resolve seven unresolved discrepancies from baseline evaluation run `fe20e2de-ab9f-4981-a699-ad734d4a5be1`. The agent viewed no original image for this purpose and no other bill. The exception is limited to these three bills and this purpose, and it does not extend to any other image or task. It does not change item 7 for any other case. Other earlier exceptions are not recorded here.

Changing anything in this section requires Ali's explicit approval.

---

## 4. Dataset findings

### 4.1 Layouts

| Layout | Bills | Consumption history | Payments | Fuel adjustment |
|---|---|---|---|---|
| IESCO / LESCO new template (same design) | IESCO_0002/0003/0005, LESCO_0001/0002; train IESCO_0004, LESCO_0005/0006 | 12 rows in a two-column table, **current month not included**; labels like `Sep25`, `SEP25`, `Aug 25` | Per row (12) | "Total FPA" in the dues column; reference month and units **only in an Urdu note** (yellow box) |
| LESCO old layout | LESCO_0008 | 12 rows `APR-25 … MAR-26`, current month not included | Per row (12) | `FPA FEB-26 @ 1.4235`; a Fuel Price Adjustment line, GST/ED on FPA lines, and Total FPA |
| KE | KESC_0002/0003/0005/0006; train KESC_0004 (net metering, see H6) and KESC_0008 | 13-bar chart (12 previous + current); values printed vertically in the bars; month names only, with year in group headings | **Only 3 rows** ("Billing & Payment History", labels `MM/YY`) | `FCA :<Mon-YY>` line with units × rate = amount, pre-tax |

Every bill therefore prints 13 consecutive months of units: 12 history months plus the current month.

### 4.2 Per-bill notes

The billing values below are non-identifying and are used for tests and checks. They come from the planning-time inspection disclosed in §3 item 10. Test-bill values are reference notes only and MUST NOT be used to tune prompts (§18.3).

| Bill | Set | Notes |
|---|---|---|
| IESCO_0002 | test | Folded, tilted photo. Aug 2026; 676 units; arrears 31,203; Total FPA 370.76 (Urdu note: Jun-26, 412 units @ 0.7503 → 371). Handwritten payment note and circled numbers (A7). The table header overlaps the Aug-25 history row (H5). Several months with payment 0. |
| IESCO_0003 | test | Clean digital. Sep 2026; protected; 58 units; payable 1,649; FPA 172 for Jul-26 (70 units, Urdu). Some payments exceed bills. |
| IESCO_0005 | test | Sep 2026; 177 units; payable 8,603; FPA 599 (Jul-26, 243 units, Urdu); May-26 payment 0; status `EX` present. |
| KESC_0002 | test | Sep 2026; 159 units; payable 7,621; `FCA :Jul-26` 298 × 2.0581 = 613.31; PAID stamp. |
| KESC_0003 | test | Sep 2026; 459 units; payable 25,246; FCA Jul-26, 622 units. |
| KESC_0005 | test | Apr 2026; **time-of-use**: off-peak and peak registers (238 + 48 = 286 units); payable 17,297; FCA Feb-26, 204 units. |
| KESC_0006 | test | Sep 2026; 371 units; payable 19,964; FCA Jul-26, 629 units. |
| LESCO_0001 | test | New template. Sep 2026; 188 units; payable 8,567; Total FPA 471 with an Urdu note stating July 26 and **0 units** (H1). Late-payment dates print as `01--CT` (H2). Meter photo with overlay. |
| LESCO_0002 | test | Sep 2026; 417 units; payable 24,372; Total FPA 806 (Urdu note: 0 units, H1). Sep-25 bill −377, payment 30,000; Oct-25 829 units. Meter photo with overlay. |
| LESCO_0008 | test | Old layout. Apr 2026; protected; 89 units; payable 1,910; FPA 136 × 1.4235 = 193.60, + GST on FPA 35 + ED on FPA 2.90 = Total FPA 231.50; arrears blank. Meter photo with overlay. |
| IESCO_0004 | train | Low-resolution phone screenshot of the new template. Sep 2026; 158 units; payable 3,535. |
| KESC_0004 | train | **Net metering**, from the user's transcription of the masked KESC_0004 preview (user-provided evidence, H6): bill month Jun-26 (`2026-06`), Customer Type NM, Net Metering Benefit −114,640.13, current-month charges 45,570.25. The user states the transcription matches the first Gemini response. Earlier planning notes, not part of the transcription and therefore unconfirmed: import registers and amount due 0. Only these four values are recorded here; the rest of the transcription is not reproduced in this SPEC. |
| KESC_0008 | train | **Description unreliable** (H6). The earlier net-metering description belongs to KESC_0004. The guide §5.5/§6.2 labels the values Apr 2026; protected slabs; 151 units; current bill 3,430.24; taxes 569.62 as KESC_0008 (O1), and §2.2's CSV example is also labelled KESC_0008. They are documented anchors only, not verified against the local KESC_0008 image: Ali verifies each field when drafting its ground truth. |
| LESCO_0005 | train | Photo. Net metering: "NET METERING CONNECTION", tariff `A-1b(03)T`, several registers, `CR` amounts, negative history units. |
| LESCO_0006 | train | Photo. Commercial tariff `A-2a(04)`; 65 units; large arrears; blank payment cells. |

All 10 test bills appear to be standard (not net-metered) connections. Net metering appears only in training (KESC_0004 and LESCO_0005; see H6).

### 4.3 Known bill-data issues

| ID | Issue | Handling |
|---|---|---|
| H1 | LESCO_0001/0002 Urdu FPA note says July 26 with 0 units while history shows July units | Report as printed; check C8 flags it |
| H2 | New-template LESCO late-payment dates print as `01--CT` | Date null; answers say it isn't legible |
| H3 | Old LESCO `RS TAX`, `PROG IT PAID FY`, `PROG GST PAID FY` lines (blank on LESCO_0008) | Retail sales tax → `gst`; year-to-date progressive lines excluded |
| H4 | Payment cells can be a printed 0 or blank | Recorded separately (`payment_cell`); Q8 words them differently |
| H5 | IESCO_0002 handwriting and the partly hidden Aug-25 history row | Handwriting ignored or masked per A7; the row is null if unreadable, and answers say so |
| H6 | KE training bills KESC_0004 and KESC_0008 were described the wrong way round in §4.2 (planning-time notes, §3 item 10). Discovered 2026-12-05 by the user's local review: KESC_0004 is the net-metering bill (bill month Jun-26). The user supplied a transcription of the masked KESC_0004 preview (its heading said KESC_0008; the user clarified that its source was the masked KESC_0004 image) and states that it matches the first successful Gemini response. These are user-provided values; no AI agent inspected the image or independently verified them. | Filenames and bill IDs are unchanged and no image was renamed or modified. §4.2 is corrected only from documented anchors. Any other per-bill note in §4.2 is treated with the same caution until Ali verifies the bill |

---

## 5. Architecture

### 5.1 Pipeline

One function, `pipeline.process_bill(source, bill_id) -> BillResult`, serves both the batch command and the UI.

1. **Decode** (`imaging.py`): open the original read-only; EXIF transpose; RGB; SHA-256 of the original bytes. Failure → `ImageError`.
2. **Redact** (`redaction.py` and `pii_detect.py`, mandatory): local detection proposes regions (§8.5); a person approves the masked preview or corrects it (§8.6); `redact()` then verifies the approved entry by `bill_id` and original hash and masks in memory → `RedactedImage`. `process_bill` only consumes approved entries: it never proposes or approves. Failure, including unavailable detection → `RedactionError`; processing stops with no API call.
3. **Resize and encode** (`imaging.py`): downscale only if the long side exceeds `MAX_IMAGE_SIDE`; PNG; SHA-256 of the masked bytes.
4. **Extract** (`extractor.py`): one Gemini call (masked image + extraction prompt + generated response schema), behind the cache. Every attempt is logged (§16.3).
5. **Validate** (`schemas.py`): strict Pydantic validation of the raw text (authoritative) on every read, cached or fresh. At most one schema-repair request per bill.
6. **Provider rule** (`checks.py`, §13.2).
7. **Normalize** (`normalize.py`, §10).
8. **Check** (`checks.py`, §13.3): arithmetic flags; never changes values.
9. **Project Level 1** (`level1.py`, §11).
10. **Answer Q1–Q12** (`answers.py`, `calculations.py`, §12), with no model call.
11. **Output**: CSV writing and verification (`exporter.py`) or UI rendering.

Free-form UI questions make one model call. The input is the validated bill JSON, the 12 answers, a facts table and the check flags: never an image or raw model text.

Invariants:

- Only decode and redaction touch the unmasked image, and only locally; nothing after stage 2 does.
- Nothing after stage 5 reads raw model text.
- Printed values are never changed after extraction.

### 5.2 Rationale

- **Direct multimodal extraction.** The hard parts are interpretive: KE vertical bar labels, Urdu FPA notes, photographed and handwritten bills, two-column history tables. A vision model reads these directly. Local OCR is used only to locate personal information for masking (§8.5); it never produces extraction values, so no second extraction system exists.
- **The model reads; code decides.** All arithmetic, normalization, classification and answer wording is deterministic Python, so answers are reproducible and testable.
- **One provider, one SDK, no abstraction layer.** The model is a configuration value.
- **Flat modules, files on disk, no database, no services, no agent frameworks.** The UI is Streamlit with a custom design system: no separate frontend.

### 5.3 Technology stack

| Concern | Choice |
|---|---|
| Language | Python 3.12 (record the exact version used in README) |
| Model API | Google Gemini API, free tier, via `google-genai` |
| Validation | Pydantic v2 (strict) |
| Images | Pillow |
| PII detection | Tesseract OCR (system binary, called through `pytesseract`), regex rules and Pillow masking; local only, no network (§8.5) |
| UI | Streamlit, with a custom design system (§15): `.streamlit/config.toml` theme, one CSS file, reusable Python components |
| Charts | Altair, which is already a Streamlit dependency (no new package) |
| Config | python-dotenv |
| Tests | pytest (plus Streamlit's `AppTest` for UI smoke tests) |
| Lint, format, types | ruff (lint and format), mypy |
| CSV, JSON, Decimal, hashing, logging, HTML escaping | Python standard library |

### 5.4 Not used

- OpenCV, PaddleOCR, EasyOCR, any cloud OCR or PII-detection service, any additional detection model, and OCR for extraction. (Tesseract is used for PII masking only, §8.5, and its detection is assistive only: review and approval remain the control, §8.6.)
- LangChain/LangGraph or any agent framework.
- Any database, any second model provider, any web backend beyond Streamlit, any PII detection other than the local Tesseract and regex rules of §8.5.
- React, Vue or any other frontend framework; Streamlit custom components that need a JavaScript build; UI component libraries; animation libraries.

---

## 6. Project structure and module responsibilities

```
pearlsense-ai/
├── README.md                      short pointer to source/README.md (for GitHub)
├── .gitignore                     also ignores /dist/ and *.stale
├── output/
│   ├── level1.csv                 generated by run_batch.py only
│   └── level2.csv                 generated by run_batch.py only
├── source/
│   ├── README.md
│   ├── .env.example
│   ├── scripts/
│   │   └── package_submission.py  checks the output and builds dist/submission.zip (git-tracked source only)
│   ├── docs/
│   │   ├── SPEC.md                this specification
│   │   └── IMPLEMENTATION_PROMPT.md  coding-agent prompt
│   ├── requirements.txt           runtime, exact pins (pip freeze)
│   ├── requirements-dev.txt       -r requirements.txt + pytest, ruff, mypy (exact pins)
│   ├── pyproject.toml             tool configuration only (ruff, mypy, pytest)
│   ├── .streamlit/
│   │   └── config.toml            base theme from brand tokens; server settings
│   ├── app.py                     Streamlit UI (pages Decode a bill, Results, Batch, Privacy); composition only
│   ├── ui_flow.py                 UI session state and flows (no Streamlit widgets)
│   ├── errors.py                  error catalogue: titles, locking kinds, batch summaries
│   ├── theme.py                   design tokens (brand-sourced), CSS loading and injection
│   ├── components.py              reusable UI components (cards, badges, banners, stepper, tables, states)
│   ├── assets/
│   │   ├── styles.css             the single custom stylesheet, built on CSS variables
│   │   ├── logo.svg               PearlSense AI logo
│   │   └── logo-icon.svg          logo mark
│   ├── run_batch.py               CLI → pipeline.process_folder
│   ├── evaluate.py                ground-truth evaluation report
│   ├── export_trajectory.py       sanitization, review index and checks for AI interaction records (§16)
│   ├── config.py                  environment variables, constants, typed errors
│   ├── schemas.py                 ExtractedBill, Gemini schema generator, NormalizedBill, Level1Bill
│   ├── redaction.py               approved masks, fail-closed checks, RedactedImage, proposal and approval, --init/--detect/--preview/--grid/--approve
│   ├── pii_detect.py              local PII detection: Tesseract word boxes and regex rules (no network, no Gemini)
│   ├── imaging.py                 decode, EXIF, resize, encode, hashes, PREPROCESS_VERSION
│   ├── extractor.py               Gemini calls, retries, schema repair, cache, interaction logging
│   ├── interaction_log.py         the single writer for runtime interaction records (§16.3)
│   ├── normalize.py               month keys, W12, KE payment join, registers
│   ├── checks.py                  provider rule, arithmetic checks
│   ├── level1.py                  projection and exact JSON writer
│   ├── calculations.py            pure numeric functions for Q1–Q12
│   ├── answers.py                 Q1–Q12 templates, facts table, free-form answer
│   ├── pipeline.py                process_bill, process_folder, BillResult
│   ├── exporter.py                template read, CSV write, verification
│   ├── prompts/                   reusable Gemini prompts (committed, versioned)
│   │   ├── extraction.md
│   │   ├── schema_repair.md
│   │   ├── freeform.md
│   │   └── CHANGELOG.md           version, date, stage, reason and content hash for every prompt version
│   ├── data/
│   │   ├── templates/             level1.csv, level2.csv (committed copies of the organizer templates)
│   │   ├── redaction.json         reviewed mask regions per image (committed; coordinates and hashes only)
│   │   └── challenge/             LOCAL ONLY: train/bills/, test/bills/
│   ├── tests/
│   │   ├── ground_truth/train/    billing values only, no images (committed)
│   │   ├── ground_truth/test/     created only after prompt-v1 (committed)
│   │   ├── fixtures/              synthetic images and hand-written fixtures
│   │   └── test_*.py
│   ├── eval/
│   │   ├── poc.md                 proof-of-concept findings
│   │   ├── reports/               static evaluation reports of an earlier, non-submitted model, with a README
│   │   ├── commit-plan.md         reconciled commit plan
│   │   ├── implementation-report.md  factual implementation report
│   │   └── ui/
│   │       ├── README.md          UI QA checklist and results
│   │       ├── brand-reference.md extracted brand tokens with source URL, selector and date
│   │       ├── design-handoff/    owner-approved design handoff (reference only)
│   │       └── screenshots/       UI QA screenshots (masked images only; never originals)
│   ├── trajectory/                SANITIZED, REVIEWED AI interaction record (committed; §16)
│   │   ├── README.md              how the record is organized and how to read it
│   │   ├── INDEX.md               one row per record: id, date, type, stage, file, review status
│   │   ├── design/                exported planning conversations (text only)
│   │   ├── coding-agent/
│   │   │   └── stage-NN/
│   │   │       ├── prompt.md      verbatim instructions given to the coding agent for the stage
│   │   │       └── sessions/      sanitized coding-agent session transcripts
│   │   └── api/
│   │       ├── calls.jsonl        sanitized runtime Gemini interaction records
│   │       └── reviewed_freeform.md  optional, hand-reviewed free-form excerpts
│   ├── logs/                      LOCAL ONLY, never committed
│   │   ├── llm_calls.jsonl        raw runtime Gemini interaction log (every attempt)
│   │   ├── runs/<run_id>/report.json  batch and evaluation run reports
│   │   └── dev_raw/               raw exported chats and coding-agent transcripts awaiting sanitization
│   ├── .masked/                   LOCAL ONLY: masked previews
│   └── .cache/                    LOCAL ONLY: extraction cache
└── demo/                          demo.mp4, or a link in source/README.md (O6)
```

Imports run one way: `app.py`, `run_batch.py` and `evaluate.py` → `pipeline.py` → the domain modules → `schemas.py` and `config.py`.

- Only `extractor.py` and `answers.answer_freeform` import the Gemini SDK.
- Both write interaction records only through `interaction_log.py`.
- Only `redaction.py` constructs `RedactedImage`.
- `app.py` uses `components.py` and `theme.py` for all presentation. `components.py` holds no business logic.

---

## 7. Data models

### 7.1 Local model (authoritative validation)

All models use Pydantic v2 with `model_config = ConfigDict(extra="forbid", strict=True, frozen=True)`, except where conversion is needed (see the validators). Amounts arrive from the model as **digit strings** and become `Decimal` only after a pattern check, so printed precision is never lost to floats.

```python
Provider   = Literal["KE", "LESCO", "IESCO"]
ChargeType = Literal["energy","fixed","fpa","quarterly_adjustment","surcharge","meter_rent","subsidy","other"]
TaxType    = Literal["gst","electricity_duty","income_tax","municipal_tax","other_tax"]
Amount     = Annotated[Decimal, BeforeValidator(parse_amount)]    # str matching ^-?\d+(\.\d+)?$ only; floats/commas rejected
IsoDate    = Annotated[date, BeforeValidator(parse_iso_date)]     # str YYYY-MM-DD only
YearMonth  = constr(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
Label      = constr(pattern=r"^[A-Za-z0-9\p{P} +]{1,60}$")   # ASCII letters, digits, any Unicode punctuation, space, "+"; no controls, symbols or other blanks
MonthLabel = constr(pattern=r"^[A-Za-z]{3}[ \-']?(\d{2}|\d{4})?$|^\d{2}/\d{2}$")
Cell       = Literal["amount", "blank", "unreadable"]

class MeterRegister(Strict):
    label: Label | None                  # "Energy - Off Peak", "Import Energy Peak"; None if unlabelled
    previous: Amount | None
    current: Amount | None
    units: Amount | None
    multiplier: Amount | None            # MF

class ChargeLine(Strict):
    type: ChargeType
    label: Label
    amount: Amount                       # Level 1 sign rules applied (subsidies, CR negative)
    units: Amount | None                 # KE Bill Calculation columns where printed
    rate: Amount | None

class TaxLine(Strict):
    type: TaxType
    label: Label
    amount: Amount

class PrintedTotals(Strict):             # every field: Amount | None
    total_electricity_charges; subsidies; net_electricity_charges; taxes_combined
    net_pct; taxes_pct; installment; adjustments; we_credit; lock_open_credit
    total_fpa; grand_total                                  # IESCO / LESCO new template
    opening_balance; payments_adjustment; previous_dues
    net_metering_benefit; outstanding_balance               # KE
    lesco_charges_total; govt_charges_total                 # LESCO old layout

class LateTier(Strict):
    window: Literal["until", "between", "after"]
    date_from: IsoDate | None
    date_to: IsoDate | None
    surcharge: Amount | None
    percent: Amount | None               # only when printed (KE 5% / 10%)
    payable: Amount | None

class FuelAdjustment(Strict):
    reference_month: YearMonth | None    # consumption month the FPA/FCA relates to
    reference_units: Amount | None
    rate: Amount | None
    source: Literal["english_line", "urdu_note", "both"] | None

class HistoryRow(Strict):
    label: MonthLabel
    units: Amount | None
    bill: Amount | None
    payment_cell: Cell                   # printed 0 → "amount"; empty → "blank"
    payment: Amount | None               # set only when payment_cell == "amount"
    status: constr(pattern=r"^[A-Z]{1,4}$") | None

class PaymentRow(Strict):                # KE "Billing & Payment History"
    label: MonthLabel
    billed: Amount | None
    paid_on: IsoDate | None
    payment: Amount | None

Evidence = Literal["customer_type_nm","net_metering_label","net_metering_benefit_line",
                   "import_export_registers","credit_cr_amount","negative_history_units"]
Note     = Literal["handwriting_present","stamp_overlaps_values","history_row_obscured",
                   "image_tilted","low_resolution","area_redacted","urdu_fpa_note_present"]

class ExtractedBill(Strict):
    provider: Provider
    tariff: constr(pattern=r"^[A-Za-z0-9()\- ]{1,20}$") | None
    customer_type: constr(pattern=r"^[A-Z]{1,6}$") | None      # KE: STAR, NM
    sanctioned_load_kw: Amount | None
    bill_month: YearMonth
    reading_date: IsoDate | None
    issue_date: IsoDate | None
    due_date: IsoDate | None
    registers: list[MeterRegister]
    units_consumed: Amount | None
    charges: list[ChargeLine]
    total_charges: Amount | None
    taxes: list[TaxLine]
    total_taxes: Amount | None
    current_bill: Amount | None
    arrears: Amount | None
    payable_within_due_date: Amount | None
    payable_after_due_date: Amount | None
    printed_totals: PrintedTotals
    late_tiers: list[LateTier]
    fuel_adjustment: FuelAdjustment | None
    history: list[HistoryRow]
    payment_history: list[PaymentRow]
    net_metering_evidence: list[Evidence]
    notes: list[Note]
```

Cross-field validators:

- `payment` is set exactly when `payment_cell == "amount"`.
- Dates are real calendar dates.
- Caps: history ≤ 13, payment_history ≤ 13, charges ≤ 20, taxes ≤ 20, registers ≤ 8, late_tiers ≤ 4.

No field can hold a name, address or identifier number.

### 7.2 Gemini response schema (generated)

`schemas.gemini_response_schema()` derives the response schema from `ExtractedBill`, so the two can't drift:

- Nested models are inlined (no `$defs` or `$ref`).
- `X | None` → a type array `["<type>", "null"]`; **every key is required**, so the model always emits each key, with null when absent.
- `Amount` → `string` (no description; the extraction prompt states the digit-string format).
- `IsoDate` → `string` with `format: date`.
- `Literal` → `enum`.
- `pattern`, length constraints, array `maxItems` and all descriptions and titles are omitted (§9.10 fallback 1, after the provider rejected the verbose 11 KB schema as having too many states for serving). The extraction prompt describes the formats and Pydantic enforces every pattern and limit locally, so the compact schema constrains shape only.

Google's structured-output documentation (checked 5 December 2026) lists these keywords:

- `type` (including `null`), `title`, `description`
- `properties`, `required`, `additionalProperties`
- `enum`, `format`, `minimum`, `maximum`
- `items`, `prefixItems`, `minItems`, `maxItems`

It does not list `pattern` or `$defs`; it says unsupported properties are ignored and that very large or deeply nested schemas may be rejected. Structured output guarantees only that the output matches the schema's shape, not that values are correct.

A unit test MUST assert that the generated schema uses only the listed keywords. Whether the chosen model accepts this schema's size and nesting MUST be proven by the proof of concept (§9.8) before the full extractor is built.

### 7.3 Derived and output models

- **`NormalizedBill`** (frozen, code-built, never sent to the model):
  - `months: dict[YearMonth, MonthUsage]`, where `MonthUsage` holds units, bill, payment_cell, payment, status, and KE `billed`/`paid_on`;
  - `window_12`: the 12 month keys before `bill_month`, oldest first;
  - `current_month` = `bill_month`;
  - `single_register: MeterRegister | None`, set only when exactly one register is printed;
  - `history_layout`: `"disco_12"` or `"ke_13"`;
  - `register_kind`: `"none"`, `"single"`, `"time_of_use"`, `"net_metering"` or `"multiple"`, classified from the register labels (§10);
  - `late_tiers`: the late tiers ordered until → between → after;
  - `flags: list[str]`: every normalization discrepancy, such as `history_gap:<key>` or `history_label_mismatch:<label>` (§10).
- **`Level1Bill`**: mirrors §2.2 exactly (18 keys, same order). Produced only by `level1.project`; `Level1Bill.to_dict()` gives the plain ordered dict (dates as ISO strings, amounts as `Decimal`) that the JSON writer serializes. Charge and tax labels stay internal; Level 1 receives only `type` and `amount`.
- **`BillResult`**: the validated `ExtractedBill`, `NormalizedBill`, check results, provider status, redaction summary (entry hash, mask count), the Level 1 dict, the 12 answers keyed by question ID, and the `bill_request_id` linking to interaction records.

---

## 8. Image handling and redaction

**Architecture (decision 27, 2026-12-05).** Redaction is automatic and local, with a person approving the result. Tesseract OCR finds text, regex rules pick out likely personal information, and Pillow paints it out. The user approves the masked preview or corrects it before anything can reach Gemini. The registry, approval validation and fail-closed gate of §8.1 and §8.3 are unchanged: detection only *proposes* an entry (`reviewed: false`), and only an approved entry can produce a `RedactedImage`. Detection is best-effort PII reduction, not guaranteed detection (§8.7). No additional AI model and no external OCR or PII service is used.

### 8.1 Configuration: `source/data/redaction.json` (committed)

The file holds coordinates and hashes only, never image content or identifier values.

```json
{
  "LESCO_0001": {
    "original_sha256": "<hex>",
    "width": 1654, "height": 2339,
    "reviewed": true, "reviewed_by": "Ali", "reviewed_on": "2026-12-05",
    "regions":    [ {"box": [x0, y0, x1, y1], "reason": "meter_photo_overlay"} ],
    "exceptions": [ {"box": [x0, y0, x1, y1], "reason": "numeric_annotation_over_printed_value"} ]
  }
}
```

- Coordinates are integer pixels of the original after EXIF orientation and before resizing; `x1 > x0`, `y1 > y0`, all within the image. Boxes are half-open: `x1` and `y1` are exclusive, so a box covers `x0 ≤ x < x1` and `y0 ≤ y < y1`.
- `reason` is one of: `meter_photo_overlay`, `reader_name`, `gps`, `timestamp`, `handwriting`, `stamp`, `consumer_number`, `reference_id`, `meter_identifier`, `other`, and the detection reasons `person_name`, `address`, `phone`, `national_id`, `email`.
- `exceptions` record reviewed areas deliberately left unmasked (A7). They are never applied as masks. The key is optional and defaults to `[]`. An exception's `reason` is one of the reasons above or `numeric_annotation_over_printed_value`, which is valid for exceptions only; a mask region with that reason is invalid.
- Every image to be sent needs an entry. `regions: []` is valid only with `reviewed: true` after the preview was seen and confirmed. Persisted entries in this file cover the 15 challenge images and are approved by Ali. Uploads of other bills are approved per session and are not written here (decision R1, approved 2026-12-05).
- New entries are created with `reviewed: false`, by `--init` (empty regions) or by detection (proposed regions). `reviewed` becomes `true` only through an explicit approval action by a person who was shown the masked preview of exactly those regions (§8.6). Coding agents never write `reviewed: true`. Any change to an approved entry's regions MUST return it to unreviewed (decision R7, approved 2026-12-05: the approval records a region-set hash).

### 8.2 What is masked

These are the known residual details from the planning-time inspection (§3 item 10). They are what the reviewer checks the proposed masks against; detection will not find all of them (§8.7). Each approved entry records the final boxes.

| Image | Residual detail | Mask |
|---|---|---|
| LESCO_0001, LESCO_0002 | Meter-photo overlay (reader name, date and time, device ID, GPS); reference-number fragments in the bank-stub line | Whole meter-photo panel; fragments |
| LESCO_0008 | Meter-photo overlay, marker writing and meter serial in the photo; reference and customer-ID fragments beside the grey boxes and in the stub line | Whole photo panel; fragments |
| IESCO_0002 | Handwritten payment note (date and bank name); circled numeric annotations over the dues and payable areas; reference fragments in the stub line | Note; fragments; circled numbers per A7 |
| IESCO_0004 | Meter photo with overlay text and meter serial | Whole photo panel |
| LESCO_0005 | Meter photos with overlays; printed meter number | Photo panels; meter number |
| LESCO_0006 | Meter-photo overlay (reader name, timestamp, GPS); printed meter number | Photo panel; meter number |
| All KESC bills | PAID stamps beside greyed payment IDs; any visible contract, account, invoice or meter-number fragment | Identifier fragments; the stamp's amount and date are kept |
| IESCO_0003, IESCO_0005 | Check for identifier fragments around grey boxes and in the stub line | Mask any fragment found; empty entry only if none |

**Always masked:** visible consumer numbers, reference IDs and meter identifiers, including fragments around existing grey boxes and in bank-stub lines. §2.2 excludes them from output, and extraction never needs them.

**Never masked:**

- meter readings and units;
- charges, taxes, totals and payables;
- dates, tariff, sanctioned load and bill month;
- history tables, FPA notes and late-payment tiers.

Meter photos are not needed, because readings are printed elsewhere on the bill.

### 8.3 `redaction.py`

- `load_config(path) -> RedactionConfig`: validates the whole file. Unknown keys, non-integer or negative coordinates, empty or inverted boxes, or unknown reasons → `RedactionError`.
- `redact(original: Image.Image, original_sha256: str, bill_id: str | None, config) -> RedactedImage`:
  1. Finds the entry by `bill_id` or by original hash.
  2. Requires `reviewed: true`, a matching hash and matching dimensions, and every box inside the image.
  3. Fills each box opaque black (`ImageDraw.rectangle`, RGB `(0, 0, 0)`) on a copy.
  4. Verifies every pixel in each box is `(0, 0, 0)` (`crop().getextrema()`).
- `RedactedImage`: a frozen dataclass holding the masked image, masked SHA-256, entry hash and mask count. It can only be constructed with a private module token. `extractor.extract()` MUST raise `TypeError` for anything else (bytes, a path, a Pillow image).
- Fail-closed conditions, each raising `RedactionError` with no API call:
  - no entry for the image (batch or upload);
  - entry not reviewed;
  - hash or dimension mismatch;
  - invalid or out-of-bounds box;
  - failed pixel verification.
  - detection unavailable or failed (Tesseract missing or not executable, an OCR error, a timeout), so the image is neither proposed nor approved;
  - preview not approved.
- Originals are opened read-only and never written. Masked output exists in memory, or in `source/.masked/` for previews.
- CLI:
  - `python redaction.py --init <dir>` writes skeleton entries (hash, dimensions, `reviewed: false`, empty regions) for images that have none. It never overwrites existing entries.
  - `python redaction.py --detect <dir>` runs detection (§8.5) on images whose entry is not reviewed and writes the proposed regions into those entries, still `reviewed: false`. It never changes a reviewed entry and prints counts and reasons only, never recognized text.
  - `python redaction.py --preview --bills <dir>` writes masked preview PNGs of the current regions (proposed or approved) to `source/.masked/` and prints, per image, the mask count, reasons and status. A preview is not a `RedactedImage` and can never be sent. `--grid` overlays a labelled 100 px grid so the coordinates of a missed region can be read off.
  - `python redaction.py --approve <bill_id>` is the owner's explicit approval after viewing that image's preview. It sets `reviewed: true`, `reviewed_by` and `reviewed_on` for exactly the regions shown, after a confirmation prompt that no flag can pre-answer.
  - Corrections (adding, removing or adjusting a region) are edits to the entry's `regions` in `redaction.json`; the tool validates them, and an edit returns the entry to unreviewed. No manual box drawing is needed unless detection missed something.
- Review checklist per image, before the reviewer approves it:
  - all residual details are covered (names, GPS, phone numbers, identifiers, handwriting, stamps, meter-photo overlays), including anything detection missed;
  - no billing information listed in §8.2 is covered;
  - exceptions are justified.

### 8.4 `imaging.py`

- Decode with Pillow, then EXIF transpose and RGB. An unreadable or empty file, or an unsupported format (only PNG and JPEG are accepted) → `ImageError`.
- After redaction, downscale with LANCZOS only if the long side exceeds `MAX_IMAGE_SIDE` (default 3072). Encode PNG.
- `PREPROCESS_VERSION` is a string constant, bumped whenever preprocessing behaviour changes.

### 8.5 Automatic detection (`pii_detect.py`)

- **Engine.** Tesseract OCR through `pytesseract` (`image_to_data`: word boxes, text, confidence), English data (`eng`; Urdu data is pending decision R2). It runs locally on the EXIF-oriented original, in memory, with a per-image timeout (default 60 s). Nothing is sent over the network, and the module never imports `google.genai` or any HTTP client.
- **Two layers.** `ocr_words(image) -> list[Word]` is the only function that calls Tesseract. `detect(words) -> list[Candidate]` is a pure function of text and boxes (regex and label rules), so it is unit-tested on plain strings with no binary. A `Candidate` is a box, a reason and a rule ID. Boxes of the words in one match are merged, padded by 4 px and clipped to the image.
- **Rules (initial).** Each rule masks only the matched span, never a whole line.

  | Rule | Detects | Reason |
  |---|---|---|
  | GPS | decimal coordinate pairs such as `31.5204, 74.3587`, hemisphere-tagged values, text after `Lat`, `Long`, `GPS` | `gps` |
  | Phone | `+92` and `03xx` mobile numbers, landline patterns with an area code | `phone` |
  | National ID | `ddddd-ddddddd-d` | `national_id` |
  | Email | `name@domain` | `email` |
  | Labelled identifiers | the value after labels such as Consumer No, Customer ID, Reference No, Ref No, Account No, A/C, Contract No (and the same for meter number and serial) | `consumer_number`, `reference_id`, `meter_identifier` |
  | Labelled names | the words after Name, Customer Name, Consumer Name, Father or Husband Name, Reader | `person_name`, `reader_name` |
  | Labelled addresses | the words after Address, Addr, Location until the end of the line | `address` |
  | Long digit runs | a stand-alone run of 10 or more digits that is not on a line with an amount, units or date keyword | `reference_id` |

- **Preserve rule.** A candidate that is only an amount, a number of units, a meter reading, a date, a tariff code or a load figure, and has no identifying label, is dropped. Bill dates are required for extraction, so dates and times are not masked automatically. A timestamp printed on a meter photo relies on the reviewer (§8.7).
- **Failure.** If Tesseract is missing or not executable, an OCR call errors or times out, or the image cannot be decoded, detection raises `RedactionError`. The image is blocked. It is never sent, and an empty result from a failed run is never treated as "nothing to mask". There is no cloud fallback.
- **Output.** Detection returns a proposed entry (`reviewed: false`) with regions, reasons and no text. Recognized text is discarded after matching (§3 item 12). The redaction summary in `BillResult` and the interaction records add `detector` (Tesseract version and rules version) for traceability.

### 8.6 Review and approval workflow

1. **Upload.** The original is read-only and its SHA-256 is computed. It is never modified, written or committed.
2. **Detect.** Local OCR and the regex rules propose regions (§8.5). The result is a proposed entry with `reviewed: false`.
3. **Mask.** Pillow paints the proposed regions on a copy, in memory. The result is a preview. It is not a `RedactedImage` and cannot be passed to `extract()` (`require_redacted` rejects it).
4. **Review.** The user sees the masked preview (the original only behind a local toggle). They approve it as it is, or correct it: remove a region that covers billing information, or add a missed region by its coordinates with the grid overlay. The preview is regenerated after each change. No manual box drawing is needed unless detection missed something.
5. **Approve.** Detection is assistive only. A bill with zero detections still goes through review and approval; an empty detection result never skips either step. An explicit approval action marks exactly the previewed regions `reviewed: true` with the reviewer and date. `redact()` then verifies the entry, the hash and the dimensions and produces the `RedactedImage`. Only that object can reach Gemini.

State flow: `proposed → (corrected) → approved`. Any failure, a missing approval, or a change after approval stops at that state with no API call. The persistence of approvals (decision R1, approved 2026-12-05) is: that the 15 challenge images are approved once by Ali and committed as coordinates and hashes, while upload approvals live in the session only.

### 8.7 Limitations (read this before trusting the masks)

- **This is practical PII reduction, not guaranteed detection.** Tesseract reads printed text. It misses or garbles handwriting, stamps, text inside meter photos (small, tilted, low contrast), low-resolution screenshots, Urdu script (without Urdu data), text over coloured or noisy backgrounds, and partly covered digits. A misread digit can also defeat a regex.
- **The rules catch obvious formats only.** Names and addresses are found only after a label. A name printed with no label, or in Urdu, is not found. Dates and times are not masked automatically, so overlay timestamps and some reader details in photos depend on the reviewer.
- **False positives mask billing information.** A long number that is not an identifier can be masked, which may cost an extraction field. The reviewer checks the preview against the "never masked" list of §8.2, and the stage 5 evaluation measures any loss (P8).
- **The reviewer is the safeguard.** Approval after viewing the preview is what lets an image be sent. The UI and the README MUST say that detection is best-effort, MUST NOT call the output anonymized or PII-free, and keep the free-tier data-use disclosure (§3 item 9, §15.6).
- **Detection can miss meter numbers or photos; review exists for that.** Zero detections is not a reason to skip the preview or the approval.
- **Unavailable detection blocks.** With no Tesseract, nothing is proposed, nothing is approved and nothing is sent.

---

## 9. Gemini integration

### 9.1 Client and settings

- SDK `google-genai`: `client.models.generate_content(model=MODEL_NAME, contents=[image_part, prompt], config={...})`.
- Config: `response_mime_type="application/json"`, `response_json_schema=<generated schema>`, temperature 0. These are the parameter names in Google's Python examples as checked on 5 December 2026. Verify them against the installed SDK version in the proof of concept.
- The API key comes from `GEMINI_API_KEY`. A missing key or model name → `ConfigError` before any work.

### 9.2 Extraction prompt (`prompts/extraction.md`)

The prompt MUST instruct the model to:

1. Transcribe values exactly as printed: no arithmetic, rounding, correction or gap-filling.
2. Write amounts as digit strings (optional leading minus, optional decimal point, printed decimals kept, no commas or currency).
3. Use null for values not printed, blank, under a grey box, under a **solid black box (local redaction)**, or unreadable. Never guess. Record payment cells as `amount` (including a printed 0), `blank` or `unreadable`.
4. Keep clearly readable handwritten numbers that represent bill information (A7), reading them exactly as written and noting `handwriting_present`. Ignore identifying handwriting and non-bill annotations. If handwriting obscures a printed value, the value is null with `handwriting_present`; if a stamp obscures one, null with `stamp_overlaps_values`. A circle or tick around a printed value does not change it. PAID and bank stamps, photo overlays and watermarks are never a source of bill values. Record their presence as `notes` codes.
5. Make `CR` amounts and subsidies negative, and keep printed negatives.
6. Use ISO dates (two-digit years are 20xx) and `YYYY-MM` for the bill month.
7. Apply guide §5.3–5.4 section rules, with per-layout guidance: KE Bill Calculation block and 13 vertical bar labels; IESCO/LESCO Consumer Detail, Meter Info, Bill Charges Breakdown and the two-column Bill History; LESCO old layout's LESCO CHARGES and GOVT. CHARGES columns.
8. Fuel adjustment: reference month, units and rate from the English line, or from the Urdu note translated to `YYYY-MM`.
9. History: one row per printed month or bar with its raw label; order doesn't matter.
10. Late tiers: window, dates, surcharge, percent if printed, payable.
11. Net-metering evidence: only the listed codes, only when visibly printed.
12. Never output names, addresses or identifier numbers. The schema has no field for them.

### 9.3 Free-form prompt (`prompts/freeform.md`)

- **Input:** the user's question, the validated bill JSON, the 12 deterministic answers, the check flags, and a facts table: tax share of the current bill, charges by type, payable tiers, W12 min/max/average units, and months above 100/200/300 units.
- **Rules:** use only the provided data; reuse the given numbers; no outside tariffs; say when the bill doesn't show something; label estimates; English only; no identifiers. Any figure the model computes itself must be marked as computed by the model (a known limitation).
- The answer is shown as model-written in the UI. It is never written to a CSV.

### 9.4 Schema-repair prompt (`prompts/schema_repair.md`)

- Used for the single repair request per bill (§9.5).
- The request contains the masked image, the extraction prompt, the previous raw response, and a **sanitized** validation-error list (field path and error type only, never the offending input values).
- It instructs the model to return the complete corrected JSON object conforming to the schema, changing only what the listed errors require, and following every rule of the extraction prompt.

### 9.5 Prompt versioning

Every prompt file in `source/prompts/` starts with a front-matter header:

```
---
name: extraction
version: extraction-v1
stage: 4
---
```

- Whenever the prompt text changes, the version label is bumped and a row is added to `prompts/CHANGELOG.md` with: version, date, stage, reason, and SHA-256 of the file content.
- Runtime records carry the name, version label and SHA-256 (§16.3).
- A test fails if a prompt file's content hash doesn't match the latest `CHANGELOG.md` row for its version. A text change therefore can't ship without a version bump and changelog entry.
- The frozen extraction prompt is also tagged `prompt-v1` in Git.

### 9.6 Retries, schema repair and provider re-extraction

| Request | Bound | Notes |
|---|---|---|
| Primary extraction | 1 per bill | |
| Transient retry | up to 2 more attempts of the same request | Only 429, 5xx or timeout. Wait the delay the API asks for (`Retry-After` header, else the `RetryInfo` `retryDelay` in the error body); otherwise exponential backoff (2 s, then 4 s). The provider's delay is honoured as given, with no cap of our own. Attempts stay bounded at 3. A 429 whose structured `QuotaFailure` details name a per-day quota is not retried (next bullet) |
| Schema repair | at most 1 per bill | `schema_repair.md`; a second invalid response → `ExtractionError` |
| Provider-mismatch re-extraction | at most 1 per bill | §13.2 |

- A bill makes 1 logical request normally and at most 3, each with up to 3 attempts.
- A daily quota exhausted or a safety block → `ModelError` immediately, without sleeping. A daily quota is recognised only from the structured `QuotaFailure` details of a 429 (a `quotaId` or `quotaMetric` naming a per-day quota); a 429 without them, or with a per-minute quota, is an ordinary transient error and follows the retry rule above.
- **Every attempt is recorded** (§16.3): primary, retries, repairs and re-extractions, whatever the outcome. Records are linked by `bill_request_id` and `parent_record_id`, so each bill's full history can be reconstructed.

### 9.7 Cache

```python
key = sha256(canonical_json({
    "masked_image_sha256": ...,            # bytes actually sent
    "original_sha256": ...,
    "redaction_config_sha256": ...,        # canonical JSON of this image's entry
    "preprocess": {"version": PREPROCESS_VERSION, "max_side": MAX_IMAGE_SIDE, "format": "PNG"},
    "model": MODEL_NAME,
    "prompt_sha256": ...,
    "response_schema_sha256": ...,
    "generation": {"temperature": 0, "response_mime_type": "application/json"},
}))
```

- Entries live in `source/.cache/` (git-ignored): raw response text, the key components, and the `record_id` of the interaction that produced it.
- Cached text is re-validated on every read.
- A cache hit is logged as a `cache_hit` record referencing the original `record_id`.
- `--no-cache` forces fresh calls.

### 9.8 Call budget and quota

| Activity | Planned requests |
|---|---|
| Proof of concept | 1 bill × up to 2 models = 2 (+ repairs) |
| Model comparison | 5 training bills × 2 models × N runs (N = 1 required; N = 3 optional) |
| Prompt iterations | about 5 per iteration on the chosen model; about 4 iterations |
| Test-set batch runs | 10 per fresh run; about 2 fresh runs |
| Free-form questions | 1 per question; about 10–20 |

Free-tier limits (requests per minute and per day, tokens per minute) vary by model and project and MUST NOT be assumed. Check them for the project before the proof of concept and record them in `eval/poc.md`.

If the limits don't cover the plan, cut in this order: N = 1, one candidate model, fewer prompt iterations. The batch paces requests to the per-minute limit.

### 9.9 Model selection

- Candidates: the current stable Gemini Flash model, and the current Pro model if it is available on the free tier.
- IDs come from the live model list (`client.models.list()`), not from memory.
- The chosen ID goes in `MODEL_NAME` and the README after evaluation (§18.4). Final decision (2026-12-06): `MODEL_NAME` must be one of `gemini-3.5-flash-lite` (default and final, owner decision 2026-12-06 stage 10f), `gemini-3.5-flash`, `gemini-3.1-flash` or `gemini-3.1-flash-lite`; any other value fails at start-up.

### 9.10 Proof of concept (before the full extractor)

1. Generate the schema from a first `ExtractedBill`; run the keyword-subset test.
2. With the masked, reviewed KESC_0004, call each candidate at temperature 0. Calls go through `interaction_log.py` with `kind: "poc"`.
3. Record in `eval/poc.md`:
   - whether the schema was accepted, or the error;
   - whether the output is valid JSON and passes strict validation (with any errors);
   - whether amounts come back as printed digit strings and absent values as null;
   - latency, tokens, rate limits, and any 429 responses;
   - the related `record_id`s.
4. If the schema is rejected, try in order: shorter descriptions and property names; flattening `printed_totals`; JSON mode without a schema plus local validation and repair.
5. Exit criterion: at least one candidate passes strict validation on KESC_0004. If none does, stop and ask Ali.

`eval/poc.md` contains no images and no raw response text beyond validated fields.

---

## 10. Normalization (`normalize.py`)

Normalization changes no printed value. It assigns keys, builds windows and joins tables, and every discrepancy becomes a flag.

**Month keys:**

- Parse each history label: a 3-letter month plus an optional 2- or 4-digit year, or `MM/YY`.
- With a year, key = `YYYY-MM`.
- KE bars (no year): the last bar is `bill_month`; walk backwards one month per bar. Month names must match the walk, or flag `history_label_mismatch`.
- Sort by key; never trust printed order.
- Duplicates, gaps, or months outside `bill_month − 12 … bill_month` raise flags and stay out of `window_12`.

**Windows:**

- `window_12` = `bill_month − 12 … bill_month − 1` (decision D1). This is the printed table for IESCO/LESCO and the first 12 bars for KE.
- Current-month units = printed `units_consumed`; for KE the last bar must match (check K5).
- KE payment rows join `months` by key (`08/26` → `2026-08`).

**Registers:**

- Exactly one register → `single_register`.
- Several → classified by label: `Energy - Off Peak/Peak` = time-of-use; `Import …` registers, or several unlabelled rows with a net-metering label = net metering.

**Other:**

- Negative units and bills are kept as printed.
- A fuel-adjustment reference month outside `bill_month − 6 … bill_month − 1` raises a flag.
- Late tiers are ordered until → between → after.

---

## 11. Level 1 projection (`level1.py`)

`project(bill: ExtractedBill, provider: Provider | None = None) -> Level1Bill` copies values from the validated model; `provider` is the result of the provider rule (§13.2) and defaults to the extracted provider. `.to_dict()` on the result is the dict that §11.1 serializes. `failed_bill(provider)` builds the all-null Level 1 for a bill that could not be read (§13.4). Neither computes or corrects a value.

### 11.1 Exact JSON writer

```python
def dumps_json(v) -> str:
    if v is None:               return "null"
    if isinstance(v, bool):     return "true" if v else "false"
    if isinstance(v, Decimal):
        if not v.is_finite():   raise ValueError("non-finite amount")
        return format(v, "f")   # exact digits, no exponent: 1243, 370.76, -0.41, 1678.50
    if isinstance(v, int):      return str(v)
    if isinstance(v, str):      return json.dumps(v, ensure_ascii=False)
    if isinstance(v, list):     return "[" + ",".join(dumps_json(x) for x in v) + "]"
    if isinstance(v, dict):     return "{" + ",".join(json.dumps(k) + ":" + dumps_json(x) for k, x in v.items()) + "}"
    raise TypeError(f"unsupported type {type(v).__name__}")   # floats rejected on purpose
```

Every output MUST round-trip: `json.loads(s, parse_float=Decimal, parse_int=Decimal)` must equal the source values with the same key order. Required tests:

| Input | Output |
|---|---|
| `1243` | `1243` |
| `370.76` | `370.76` |
| `-0.41` | `-0.41` |
| `1678.50` | `1678.50` |
| `-38209` | `-38209` |
| `0` | `0` |
| `Decimal("1E+3")` | `1000` |
| NaN, Infinity | rejected |
| float | `TypeError` |

### 11.2 Common field rules

| Field | Source |
|---|---|
| `provider` | Result of the provider rule (§13.2) |
| `tariff`, `sanctioned_load_kw`, `bill_month`, dates | Copied |
| `previous_reading`, `current_reading` | `single_register` values; with several registers, per A2 (approved default `null`, `# DECISION A2`) |
| `units_consumed` | Printed current-month total; `null` if none is printed |
| `charges`, `taxes` | `[{type, amount}]` in printed order; `[]` when none or only a combined tax amount |
| `total_charges`, `total_taxes`, `current_bill`, `arrears`, `payable_within_due_date`, `payable_after_due_date` | Copied (check C2 verifies payable_after is the highest tier) |

### 11.3 KE (Bill Calculation block)

- Charges:

  | Printed line | Type |
  |---|---|
  | Fixed Charges | `fixed` |
  | Variable … | `energy` |
  | Uniform Quarterly Adjustment | `quarterly_adjustment` (printed sign kept) |
  | `FCA :<month>` | `fpa` |
  | Additional Surcharge (PHL) | `surcharge` |

- `total_charges` = Electricity Charges.
- Taxes: Electricity Duty → `electricity_duty`; Sales Tax → `gst`; MUCT (KMC) → `municipal_tax`. `total_taxes` = Taxes and Duties.
- `current_bill` = Current Bill Amount (the guide's KE example shows 3,430.24 and labels it KESC_0008; see §4.2 H6 and O1).
- `arrears` = Previous Dues with sign.
- `payable_within_due_date` = Amount Payable within Due Date; `payable_after_due_date` = the 10% LPS amount.
- Net Metering Benefit and Outstanding Balance are outside the charges section. They stay in `printed_totals`.
- **`printed_totals` on KE bills (training ground truth).** The printed subtotal `Electricity Charges` maps to `printed_totals.total_electricity_charges`. The printed `Electricity Charges for current month` does not map to `printed_totals.net_electricity_charges`, because it includes taxes; that field stays null on KE bills. KE Level 1 does not read these two fields (it uses the charge lines and `total_charges` above).
- **KE late tiers (training ground truth).** A late tier is recorded only where the bill labels its amount: the Amount Due box lines and the Bill Calculation "Amount Payable" and "Late Payment Surcharge" lines. The Due Date box lines of the form "Till <date> Rs.<amount>" under "Please pay within due date and save" carry no label that says payable or surcharge, so they are not recorded as a tier and no payable is inferred from them.

### 11.4 LESCO old layout (LESCO_0008)

- Charges (LESCO CHARGES column):

  | Printed line | Type |
  |---|---|
  | Cost of Electricity | `energy` |
  | Meter Rent, Service Rent | `meter_rent` |
  | Fuel Price Adjustment | `fpa` |
  | F.C Surcharge | `surcharge` |
  | Quarterly Tariff Adjustment | `quarterly_adjustment` |
  | Fixed Charges | `fixed` |

  "Units Consumed" is a quantity and is excluded. `total_charges` = the column's TOTAL.
- Taxes (GOVT. CHARGES column):

  | Printed line | Type |
  |---|---|
  | Electricity Duty, ED on FPA | `electricity_duty` |
  | GST, GST on FPA, RS Tax | `gst` |
  | Income Tax (and on FPA) | `income_tax` |
  | Extra Tax, Further Tax (and on FPA) | `other_tax` |

  Progressive year-to-date lines are excluded (H3). `total_taxes` = the column's TOTAL.
- `current_bill` = CURRENT BILL; `arrears` = ARREAR/AGE (blank → null); payables as printed, with the later amount for after.

### 11.5 IESCO and LESCO new template

- Confirmed by the guide: `taxes = []`, `total_taxes` = Taxes (combined amount only); `current_bill` = Current Bill; `arrears` = Arrears (printed 0 → 0); `payable_after_due_date` = the After amount (the highest).
- **A1, approved default (`# DECISION A1`):**
  - `charges = [{energy: Total Electricity Charges}, {subsidy: −Subsidies}]`, with the subsidy line omitted when printed 0;
  - `total_charges` = Net Electricity Charges;
  - Total FPA is not a charge line. It stays in `printed_totals.total_fpa` and is used in Level 2.
- The A1 mapping MUST live in one function (`level1._map_disco_new_template`) with a test, marked `# DECISION A1`, so it can be switched in one place if the scoring assumption (O2, §21.3) is ever contradicted.

---

## 12. Level 2 answering

All 12 answers come from `NormalizedBill` through pure functions in `calculations.py` and templates in `answers.py`, with no model call. Question text is always read from the template CSV, never from code.

### 12.1 Conventions

- Amounts: `PKR 1,234.56`, showing decimals only when printed or computed. Units: `N units`. Months: `September 2025`. Percentages and averages: 2 decimals (owner decision of 2026-12-06: decimals always show 2 places).
- Every answer names the months and values it used.
- Q10–Q12 start with "Estimate:" and state the method in one sentence.
- Missing data: "The bill doesn't show …, so …". Partial data: say how many months were usable.
- Where two meanings are reasonable, state the one used or answer both.
- A percentage change is given only when its baseline is greater than 0. Otherwise give the difference alone, with the reason.
- **W12** = the 12 months before the bill month; **C** = current-month units; **B** = bill month. A payment matches a bill within PKR 1, because printed payments are rounded.
- No identifiers, no outside tariffs, no LLM.

### 12.2 Questions

The question text MUST match the template exactly, including the straight apostrophe in "don't".

**Q1. Is this a net-metered (solar) connection or a standard connection? How did you tell?**

- **Rule:**
  - Net-metered if any strong evidence is present: `customer_type_nm`, `net_metering_label`, `net_metering_benefit_line`, `import_export_registers`.
  - Credit amounts or negative history units alone don't count; a standard KE bill can show Previous Dues of −0.41.
  - Time-of-use (peak/off-peak) registers are not net metering.
- **Answer:** the verdict plus the evidence. For a standard bill, state what's absent (single register, or time-of-use registers without an import/export pair; no net-metering label; KE customer type shown, e.g. STAR rather than NM).
- **Missing data:** if the meter area is obscured and there's no evidence, answer "appears standard" and name the hidden area.

**Q2. Which month in the last 12 months had the highest units consumed?**

- **Rule:** the maximum over W12, listing every month on a tie, plus one sentence on whether C would change the result.
- **Missing data:** unreadable months are excluded and named.

**Q3. How much fuel adjustment am I being charged (shown as FPA or FCA on the bill), and for which month?**

- **Answer:** every printed fuel-adjustment figure with its own label, plus both month meanings: the consumption month it relates to (reference month) and the bill month it's charged on.
  - KE: the `FCA :<month>` line with units × rate. It sits inside Electricity Charges, before taxes.
  - LESCO old layout: Fuel Price Adjustment, the GST and ED on FPA lines, and Total FPA.
  - IESCO/LESCO new template: Total FPA, plus units and rate from the Urdu note when present.
  - Say "including tax" only where the bill itemises it.
- **Missing data:** if the reference month isn't printed, say so. If the printed reference units differ from that month's history units, say so (H1).

**Q4. If I don't pay on time, what late payment surcharges will be added?**

- **Answer:** each tier's date window, surcharge and payable amount. Give the percent only where printed (KE 5% / 10%).
- **Missing data:** an illegible date → "the date isn't legible on the bill" (H2). No surcharge is claimed unless the printed values support it: either no tiers are printed, or no surcharge is positive and every tier has a printed payable ≤ 0. A printed positive surcharge is always listed, and a null payable never hides it or turns the answer into "no surcharge".

**Q5. Am I consuming more units than in the same month last year?**

- **Rule:** difference = C − units(B−12). Give the percentage (difference ÷ last year × 100) only when last year's units are > 0; otherwise give the unit difference and the reason.
- **Missing data:** either value null → unavailable.

**Q6. What are my average monthly units consumed, and how does this month compare?**

- **Rule:** average = mean of non-null W12 units, stating n. Compare C as a difference, plus a percentage when the average is > 0. C is excluded from the average.
- **Missing data:** fewer than 12 months → "average of the n months shown".

**Q7. How many more units do I consume in summer (June-August) than in winter (December-February)?**

- **Rule (D2):** summer = Jun + Jul + Aug in W12; winter = Dec + Jan + Feb in W12, with months named with years. Report the difference of totals and the difference of monthly averages. A negative result reads "fewer".
- If a season month is the current month, it's outside W12; say which year was used (e.g. IESCO_0002, an August 2026 bill, uses August 2025).
- **Missing data:** a partial season → averages only, naming the missing month. A whole season missing → unavailable.

**Q8. Looking at the payments for the 12 months shown on the bill, have I been paying every bill?**

- **Classification per month,** in this order (first match wins):
  1. Bill ≤ 0 → nothing due.
  2. `payment_cell = amount` and payment = 0 → no payment recorded (an explicit printed zero).
  3. `payment_cell = amount` and payment ≥ bill − 1 → paid.
  4. `payment_cell = amount` and 0 < payment < bill − 1 → partial payment.
  5. `payment_cell = blank` → not shown; `unreadable` → unknown. Neither counts as unpaid.
- **Wording:** a printed zero and a blank cell are worded differently, e.g. "the bill shows a payment of PKR 0 for March 2026" vs "no payment amount is printed for May 2026". A month with no usable history row at all is worded "there is no usable history row for …", never as a blank payment cell.
- **Verdict:** "yes" if every month is paid or nothing due; "no" if any month has no payment recorded or a partial payment; otherwise "can't confirm", naming the not-shown or unknown months.
- **Coverage:** DISCO bills use the 12 W12 rows. KE prints only 3 payment rows; say so and judge those.
- **Always add:** the bill doesn't show whether a later payment covered an earlier bill, and past due dates aren't printed, so nothing is said about paying on time.

**Q9. Have my units consumed gone up or down over the last 3 months?**

- **Rule (D6):** the sequence B−2, B−1, C. The overall direction compares C with B−2, and each step is described. Steps in opposite directions → "mixed" (e.g. 70 → 49 → 58 is down overall, up last month).
- **Missing data:** with a null month, give the trend over the remaining pair and say so.

**Q10. Based on the 12 months trend, how many units should I expect to consume next month?**

- **Rule (D3):** R = units(B−11), the same month last year as next month. Cross-check A = mean(B−2, B−1, C).
- **Answer:** "Estimate: about R units, the same month last year", then A and the difference between R and A (percent when A > 0). No threshold and no blending; describe a wide difference as making the estimate uncertain.
- **Missing data:** R null → A as the estimate, with the method stated; both null → unavailable.

**Q11. If I wanted to spread my electricity cost evenly across the year, how much should I set aside each month?**

- **Rule (D4):** the mean of printed bill amounts for months in W12 (up to 12 for DISCO bills; up to 3 for KE, from the payment table). Zero or negative bills are included as printed and mentioned. Per A6 (approved default, `# DECISION A6`): the current bill is excluded.
- **Always disclose:**
  - n and which months;
  - for KE, that the months are consecutive and may be seasonal;
  - if any W12 month shows less paid than billed, or the current arrears are non-zero, that printed bills may include carried balances and the average can overstate.
- No reconstruction of balances.
- **Missing data:** no printed bill amounts → unavailable.

**Q12. If I consume the same units as last month, what would my bill be roughly?**

- **Rule (D5):** answer both meanings, with no tariff or slab calculation:
  - (a) Last month = this bill's month (C): roughly `current_bill`.
  - (b) Last month = B−1: "you used N units and were billed PKR X", from the history or KE payment table, with Q11's carried-balance caveat when it applies.
- **For (a), explain the gap** between `current_bill` and `payable_within_due_date` using printed components only, each named with its amount when non-zero:
  - DISCO: arrears, installment, adjustments, W.E credit, lock open credit, Total FPA.
  - KE: previous dues.
  - LESCO old layout: Total FPA and any arrears.
- Arrears, installments and adjustments aren't driven by consumption, so they're excluded from the rough figure. Note that an installment may recur; the bill doesn't show how many remain unless printed. Note that the fuel adjustment changes monthly.
- If the named components don't account for the gap within PKR 1, list them and say they don't fully explain it. Don't guess the remainder.
- **Missing data:** (b) is unavailable when B−1 has no printed bill; (a) is still answered.

---

## 13. Validation and error handling

### 13.1 Schema validation

- Strict Pydantic on every response, cached or fresh. Unknown keys and pattern violations are rejected, never stripped.
- On failure: one schema-repair request, then `ExtractionError`.
- Only validated objects move downstream.

### 13.2 Provider rule

| `bill_id` prefix | Expected provider |
|---|---|
| `KESC_` | KE |
| `LESCO_` | LESCO |
| `IESCO_` | IESCO |
| other | none |

1. Extracted provider matches the expected one → proceed.
2. Mismatch → one fresh extraction, bypassing the cache, with the same prompt and no hint (logged as `provider_reextraction`).
3. Still mismatched → status `provider_mismatch`. If the re-extraction itself fails (`ModelError` or `ExtractionError`), the valid first extraction is kept and flagged `provider_mismatch` the same way; the bill does not fail. Level 1 `provider` = the expected value (the organizer's file label). Other fields are kept but flagged. The bill is listed in the run report and console, and the batch exits with code 2. The UI shows a warning. The mismatch is never exported silently.
4. No expected provider (an upload with another name) → the extracted value, shown as "detected from the bill, not cross-checked".

### 13.3 Arithmetic checks (`checks.py`)

Each check returns `pass`, `flag` or `n/a` with the compared numbers. Tolerances: PKR 1 for amounts, 1 unit for units, 0.01 for percentages. Checks never change values.

| ID | Scope | Check |
|---|---|---|
| C1 | All | Each late tier's payable − payable_within = that tier's surcharge |
| C2 | All | payable_after_due_date = the highest tier payable |
| C3 | All | Single register: (current − previous) × MF = units_consumed |
| C4 | All | Σ charge amounts = total_charges (when both are printed) |
| C5 | All | Σ tax amounts = total_taxes (when lines are listed) |
| C6 | All | reading_date ≤ issue_date ≤ due_date |
| C7 | All | 12 distinct history months exactly in W12; labels consistent with B |
| C8 | All | FPA reference units = that month's history units (expected flag: LESCO_0001/0002) |
| N1 | IESCO/LESCO new | Total Electricity Charges − Subsidies = Net Electricity Charges |
| N2 | IESCO/LESCO new | Net + Taxes = Current Bill; net % + taxes % = 100 |
| N3 | IESCO/LESCO new | Current Bill + Arrears + Installment + Adjustments + credits + Total FPA = Grand Total = Payable within |
| L1 | LESCO old | LESCO total + Govt total = Payable within; Current Bill + Total FPA = Payable within |
| L2 | LESCO old | FPA line = rate × reference units; FPA + GST on FPA + ED on FPA = Total FPA |
| K1 | KE | Each charge line: units × rate = amount |
| K2 | KE | Electricity Charges + Taxes and Duties = Current Bill; Opening Balance + Payments = Previous Dues |
| K3 | KE | Current Bill + Previous Dues = Payable within (±1). If that sum is zero or negative (a credit covers the bill, as on net-metering bills), the printed payable passes if it is zero (±1) or equals that sum (±1), since nothing is due; any other payable flags |
| K4 | KE | 5% / 10% LPS = 5% / 10% of Electricity Charges |
| K5 | KE | 13 bars; last bar = units_consumed; FCA units = the referenced month's bar |

Hand-verified on printed test values:

- IESCO_0003: 2636 − 1393 = 1243; 1243 + 234 = 1477; 1477 + 172 = 1649; 1649 + 62 = 1711; 1649 + 124 = 1773.
- KESC_0002: 6359.24 + 1261.29 = 7620.53; 5% × 6359.24 = 317.96.
- LESCO_0008: 938.5 + 193.60 + 38.27 + 31.19 + 400 = 1601.56; 14.54 + 256 + 35 + 2.90 = 308.44; 1601.56 + 308.44 = 1910.

A pass doesn't prove extraction is correct, and a flag can be the bill's own inconsistency.

### 13.4 Errors

| Error | Cause | Batch | UI |
|---|---|---|---|
| `ConfigError` | Missing API key or model name; invalid configuration | Stop before any work | Which variable to set |
| `ImageError` | Unreadable, unsupported or empty image | Bill fails; others continue | "This file couldn't be opened as an image" |
| `RedactionError` | Missing, unapproved, mismatched or invalid entry; failed pixel check; detection unavailable or failed | Bill fails with no API call; others continue | "This image has no approved redaction, so it won't be sent" plus the reason (for example "local text detection is unavailable") |
| `ModelError` | API failure after retries; quota exhausted; safety block | Bill fails; others continue | Cause in one line, with retry |
| `ExtractionError` | Schema invalid after the repair request | Bill fails; others continue | "The bill couldn't be read reliably" |
| `TemplateError` | Missing template, unknown `question_id`, missing image, missing bills folder | Stop | Which file or ID, and the README step |

- A failed bill still gets rows, so no cell is empty. Level 1 gets all 18 keys with `null`, `[]` for lists, and `provider` from the `bill_id` prefix. Each Level 2 answer states the bill couldn't be read.
- **Exit codes:** 0 = every bill succeeded with no review items; 1 = any bill failed, verification failed, a template bill has no result, no bills were processed, or the run could not start or finish its output; 2 = completed with review items (e.g. `provider_mismatch`).
- Stack traces go to the local log (`source/logs/errors.log`: frames and exception type, the message withheld), not the screen. An unexpected exception in one bill fails only that bill with a controlled failed result; the batch continues. Output and report I/O errors end the run with exit code 1, not a traceback.

---

## 14. Batch processing and CSV export

```bash
cd source
python run_batch.py --bills data/challenge/test/bills --templates data/templates --out ../output [--no-cache] [--stage NN] [--pace SECONDS]
```

1. Create a `run_id`. Retire any earlier `level1.csv` and `level2.csv` in the output folder as `*.stale` (never deleted), so a failed run leaves no pair that looks current. Read both templates with `csv.DictReader`, keeping header and row order. The expected bills are those named by both templates, which must name the same bills, and the templates must have exactly 10 Level 1 and 120 Level 2 rows, whatever they contain; otherwise stop with exit 1 before any request.
2. Resolve `<bill_id>.png|.jpg|.jpeg` in the bills folder. A missing folder or image → `TemplateError`.
3. Run `process_bill` sequentially, paced to the rate limit, with progress shown on the console or through a UI callback.
4. Publish atomically: write both files to temporary paths in the output folder, verify them (step 6), and only then rename both into place. On a verification failure, an I/O error or an interruption, neither file is published and the temporaries are removed. Other files in the folder are never touched. Level 1 file: `bill_id` plus `dumps_json(project(...))`, via `csv.writer` (default quoting doubles inner quotes), UTF-8, `newline=""`.
5. Write `level2.csv`: for every template row, the answer for (`bill_id`, `question_id`), with `question` copied unchanged. An unknown `question_id` → `TemplateError`.
6. **Verify** by re-reading both files:
   - 10 and 120 rows;
   - headers and row order identical to the templates;
   - `bill_id`, `question_id` and `question` byte-identical;
   - no empty cell;
   - every JSON cell parses (Decimal mode) to exactly the 18 keys, in order, with the right types.
   Failure → exit 1.
7. Write a local run report to `source/logs/runs/<run_id>/report.json`: per-bill status, provider status, check flags, model, prompt versions and hashes, schema hash, cache hits, `bill_request_id`s, Git commit.

`output/` contains only the two CSVs, produced by this command. **Never** write or edit CSV content by hand.

---

## 15. User interface (Streamlit)

The UI is a primary quality focus and part of the acceptance criteria (§15.9). It MUST look like a professionally designed 10Pearls product, a clean, modern enterprise SaaS dashboard, and not like default Streamlit, a generic hackathon dashboard or a copy of the corporate website. It stays within Streamlit: no React or other frontend framework.

### 15.1 Brand reference and design tokens

- **Source of truth:** the live https://10pearls.com/ site. Brand colors and typography MUST be taken from the site's actual CSS or computed styles. **Never guess or approximate a brand value.**
- **Extraction procedure** (stage 9a):
  1. Download the homepage HTML and its linked stylesheets to a temporary folder outside the repository.
  2. Extract hex/rgb values, `font-family` declarations and CSS custom properties.
  3. Identify the values used by the header/navigation, primary buttons, links, headings, body text, footer and accent icons.
  4. Where the CSS is ambiguous, ask Ali to read computed styles in browser DevTools for those elements.
- **Record:** `source/eval/ui/brand-reference.md` lists every brand token with its value, source URL, CSS selector or element, and the date read. Downloaded site files MUST NOT be committed.
- **Unverifiable values:** if a value can't be verified, leave it marked `UNVERIFIED` and ask Ali. Never ship a guessed brand value as if it were sourced.
- **Token set** (`theme.py`, mirrored as CSS variables in `styles.css`):
  - Brand (sourced): `--ps-navy` (primary deep navy), `--ps-navy-strong` (darker variant if present), `--ps-accent` (the primary brand accent), and `--ps-accent-2` only if the site clearly uses a second accent.
  - Neutrals: white, `--ps-surface` (page background), `--ps-surface-raised` (cards), `--ps-border`, and text tones `--ps-text`, `--ps-text-muted`, `--ps-text-subtle`. Chosen as refined, slightly cool neutrals that harmonize with the brand navy, documented with their derivation.
  - Semantic: `--ps-success`, `--ps-warning`, `--ps-danger`, `--ps-info`, each with a tinted background variant. These are functional colors, chosen to harmonize with the brand and meet contrast (§15.7). They are not presented as brand colors.
  - Focus: `--ps-focus` (a visible ring color, ≥ 3:1 against adjacent colors).
  - Typography:
    - The site's heading and body font families if they are freely licensed for this use (e.g. available on Google Fonts). Otherwise a documented open-source fallback with similar character, noting the reason.
    - A system-font fallback stack is always included.
    - Numerals use `font-variant-numeric: tabular-nums` in tables and metrics.
  - Scale:
    - Type: 12 / 14 / 16 / 20 / 24 / 32 px, body 16 px, line-height 1.5 body, 1.25 headings.
    - Spacing: 4 px base (4, 8, 12, 16, 24, 32, 48, 64).
    - Radius: 6 px for controls, 12 px for cards.
    - Borders: 1 px `--ps-border`.
    - Shadows: two levels only, both subtle (e.g. `0 1px 2px` and `0 4px 16px` at low opacity).
    - Content max width about 1200 px.
- **Style rules:** deep navy, white and refined neutrals dominate. The accent is used sparingly, for primary actions, active navigation, key highlights and chart emphasis. No decorative gradients, no heavy animation, no decorative illustrations. Transitions are ≤ 150 ms and disabled under `prefers-reduced-motion`.
- **Brand assets:** the product is branded "PearlSense AI" with an original wordmark. The 10Pearls logo or other trademarked assets MUST NOT be embedded unless the organizers confirm it's allowed (O8). No imagery or layout is copied from the website.

### 15.2 Styling implementation

- `.streamlit/config.toml` sets the base theme (primaryColor, backgroundColor, secondaryBackgroundColor, textColor, font) from the tokens. The default Streamlit appearance MUST NOT be the final design.
- `assets/styles.css` is the **only** custom stylesheet. `theme.inject()` loads it once per session, at the top of `app.py`.
  - Styles target the app's own class names (`.ps-card`, `.ps-badge`, …) wherever possible.
  - Overrides of Streamlit internals use `data-testid` selectors only. They are kept together in one clearly commented block, because they can change between Streamlit versions. The Streamlit version is pinned.
  - Hide Streamlit's default menu, footer and "Deploy" chrome. Keep the sidebar collapse control for accessibility.
- `components.py` provides reusable components with typed signatures:
  - `app_header`, `page_title`, `kpi_card`, `info_card`, `badge` (status chip), `banner(kind=success|warning|error|info)`, `stepper`, `empty_state`, `error_state`, `data_table`, `section`, `answer_card`, `privacy_notice`, `consumption_chart`.
  - Screens are composed only from these and Streamlit primitives. No inline style strings in `app.py`.
- **Security:** every dynamic value inserted into HTML (`st.markdown(..., unsafe_allow_html=True)`) MUST go through `html.escape`. Model-written free-form answers are rendered as escaped text, never as raw HTML.
- **Charts:** Altair, styled from the tokens (brand navy for history bars, accent for the current month, neutral gridlines, tabular numerals, accessible tooltips). No default Streamlit chart colors.

### 15.3 Information architecture

- **App shell:**
  - Left sidebar navigation with four destinations: **Dashboard**, **Bill details**, **Ask about this bill**, **Batch results**. Use `st.navigation`/pages if the pinned Streamlit version supports it; otherwise a styled sidebar radio.
  - Top header: the PearlSense AI wordmark and, on the right, compact status chips for model, redaction configuration (all reviewed / N pending) and cache.
  - Sidebar footer: the privacy notice (§15.6) in compact form, with "Learn more" expanding the full text.
- **Destinations vs screens:** there are four sidebar destinations. The §15.4 screens 2 (redaction and extraction progress) and 3 (bill overview) are states of the **Dashboard** page, not separate destinations. Screens 4, 5 and 6 map to Bill details, Ask about this bill and Batch results.
- **Session state** holds the current `BillResult`, the Q&A history and the last batch report. Navigating never re-extracts.

### 15.4 Screens

Six screens on four destinations (§15.3): screens 1 to 3 are the Dashboard page and its states.

1. **Dashboard and upload**
   - Page title, one-line purpose, and an upload card with a styled drop zone (PNG/JPEG; size and format guidance shown).
   - The upload card states the detection limitation (§15.6, §8.7): personal details are detected automatically and locally, detection is best-effort, and the user reviews and approves the masked preview before anything is sent.
   - A secondary option to pick a local sample or challenge bill (hidden when no local data exists).
   - A "Recent in this session" list of bills processed in the session (session only, no persistence).
   - A privacy notice card.
   - Empty state when nothing has been processed: a short explanation and the primary action.
2. **Redaction and extraction progress**
   - A stepper with six stages: Decode → Redact → Review → Extract → Validate → Answer, showing pending / active / done / failed.
   - The review step: the masked preview ("What will be sent to Gemini") with the detected regions, mask count and reasons; **Approve and continue**, the only way forward; controls to remove a region or add one by coordinates, with the grid overlay; and a short limits note (§8.7). The original is shown only behind a toggle labelled "Show original (local only)", off by default. Screenshots and the demo always use the masked view.
   - Extract stays disabled until the user approves the previewed regions, and changing a region withdraws the approval. When detection or redaction fails, it stays disabled with a blocked state. No other confirmation enables it.
   - During extraction: the active step text and a spinner or skeleton placeholders. Never a frozen screen.
3. **Bill overview** (shown on completion)
   - A KPI row: **Payable within due date** (with due date) as the primary card; Current bill; Units consumed; Bill month; Provider and tariff badge.
   - Check summary chip (e.g. "17 checks passed · 1 flag").
   - Provider status banner when the provider is mismatched or not cross-checked.
   - Late-payment tiers as a compact timeline: due date → tier 1 → tier 2, with amounts.
4. **Bill details** (tabs within the page)
   - *Charges and taxes*: two tables (label, type badge, amount right-aligned with tabular numerals) with printed subtotals and totals emphasized.
   - *Readings*: dates and the register table (time-of-use and net-metering registers clearly labelled).
   - *Consumption history*: the Altair bar chart of W12 plus the current month (current highlighted in accent), and a compact table of months, units, bill, and payment status badge (paid / partial / no payment recorded / not shown / unknown, matching Q8 classification).
   - *Fuel adjustment*: amount(s), reference month, units and rate.
   - *Checks*: every check with status badge and compared values.
   - *Level 1 JSON*: exactly as exported, in a code block with a copy action.
5. **Ask about this bill**
   - The 12 standard questions as a clean selectable list or card grid. Selecting one shows an answer card.
   - A free-form question input with a submit button.
   - Answer cards show the question, the answer, a source badge ("Calculated from the bill" for Q1–Q12, "Model-written" for free-form), an "Estimate" badge where applicable, and, when a question has two interpretations, both clearly separated.
   - A session Q&A history.
   - A neutral empty state when no bill is loaded, linking to the Dashboard.
6. **Batch results and CSV export**
   - A form for the bills, templates and output folders (defaults prefilled), and a primary "Generate CSVs" action.
   - A per-bill progress list with status badges.
   - A results table: bill, provider, status, provider status, flag count, cache hit.
   - A verification summary card: rows 10/120, order, empty cells, JSON keys, exit code, with success or error styling.
   - Download buttons for both CSVs, and the output path shown.
   - Review items (exit code 2) listed in a warning banner.

### 15.5 States

Every screen MUST define and render these states using the shared components:

- **Empty:** no bill loaded, no batch run yet. Explanatory text and the next action.
- **Loading:** a stepper or skeleton with descriptive progress text. Long operations show which bill or step is running.
- **Success:** a concise confirmation banner (e.g. "Bill extracted and validated").
- **Warning:** check flags, provider not cross-checked, partial data (e.g. KE's 3-month payment history), estimates.
- **Error:** one per typed error (§13.4). Each has a plain-language title, what happened, what to do next, and a collapsed "Technical details" expander. No raw stack traces.
- **Blocked (privacy):** detection unavailable or failed (for example Tesseract missing), an invalid redaction entry, or a preview that was not approved. Explains the gate and what to do next. It has no override.
- **Awaiting review:** the masked preview is shown and approval is pending. Extract is disabled.

Status is never conveyed by color alone. Every badge and banner pairs color with an icon or text label.

### 15.6 Privacy notice wording (UI and README)

"Images are masked on this computer before anything is sent: local text recognition looks for likely personal details such as names, coordinates, phone numbers and identifiers, and you review and approve the masked preview before it is sent. Detection is best-effort and can miss things, so check the preview. Masked images and prompts are sent to the Google Gemini API free tier, where Google may use submitted content to improve its products and human reviewers may read it. This notice is for transparency; it does not replace your review. Don't upload bills containing personal information you are not willing to review."

Detection limitation wording (UI upload card, review step and README): "Personal details are detected automatically on this computer using text recognition and pattern rules. This reduces personal information in the image but does not guarantee its removal: handwriting, stamps, photos and unusual formats may be missed. Check the masked preview and add any missing area before you approve. If detection is unavailable, the image is blocked and never sent."

### 15.7 Accessibility and responsiveness

- WCAG 2.1 AA: text contrast ≥ 4.5:1 (≥ 3:1 for large text and UI boundaries), verified for every text/background token pair and recorded in `brand-reference.md`.
- Visible keyboard focus (`--ps-focus` ring); logical tab order; all controls labelled; images have alt text ("Masked bill image sent to Gemini").
- Charts have a text or table equivalent (the history table).
- No information conveyed only by color; `prefers-reduced-motion` respected.
- Responsive at 1440, 1024, 768 and 390 px widths:
  - KPI rows wrap to 2 columns and then 1.
  - Tables scroll horizontally inside their card rather than overflowing the page.
  - The sidebar collapses on narrow screens.

### 15.8 Content style

Sentence-case labels; short, specific copy; amounts as `PKR 1,234.56`; months as `September 2025`; no jargon in user-facing text (e.g. "Payment not shown on bill", not "payment_cell=blank"); identifiers are never displayed.

### 15.9 UI acceptance criteria

The UI is accepted only when all of these hold:

1. Brand tokens in `brand-reference.md` are sourced from the live site with evidence; no `UNVERIFIED` brand value remains without Ali's sign-off.
2. No default Streamlit styling is visible in the final screens: theme, typography, components, charts and Streamlit chrome are all customized.
3. All six screens (§15.4) and all states (§15.5) are implemented with shared components. Screenshots in `eval/ui/screenshots/` cover, at 1440 px, the Dashboard (empty, progress, overview), Bill details, Ask about this bill, Batch results, the blocked state and one error state, and, at 390 px, the Dashboard. Further screenshots are optional (§20). Screenshots use masked images only, and only Ali inspects those that contain a bill image (§3 item 7).
4. The contrast check passes for every token pair used for text or UI boundaries.
5. Keyboard-only navigation reaches every control with visible focus.
6. No HTML injection is possible: dynamic values are escaped (unit-tested in `components.py`).
7. UI numbers match the CSV outputs exactly for the same bill. UI and batch use the same `BillResult`.
8. No React or other frontend framework, no JavaScript build step, no new runtime dependency beyond the stack in §5.3.

---

## 16. AI interaction records, logging and PII

The challenge requires the LLM interaction history (trajectory), the AI API prompts and the coding-agent prompts. PearlSense AI keeps a complete, organized and reviewable record of AI-assisted development, made of three record types. This structure MUST be created and used from stage 0 onward. It is not documentation only.

1. **Reusable runtime prompts**: `source/prompts/` (§9.2–9.5), committed and versioned.
2. **Runtime Gemini interactions**: every API request the application makes, logged locally in full and exported in sanitized form.
3. **Development interactions**: the planning conversations and every coding-agent stage (implementation, debugging, code review, testing), preserved as they happened.

### 16.1 Principles

- **Real records only.** Records are verbatim exports of interactions that happened. Conversations are **never** fabricated, reconstructed, summarized as if verbatim, or back-filled. If an interaction wasn't captured, `INDEX.md` gets a *gap* entry stating what is missing and why, and nothing is reconstructed.
- **Everything traceable.** Every record carries a stage ID, a timestamp and, where relevant, prompt versions, the Git commit and the run ID.
- **Raw stays local.** Raw logs, raw transcripts, challenge images, personal information, API keys and environment values never enter the repository. Only sanitized, human-reviewed files under `source/trajectory/` are committed.
- **Deliberate publication.** Nothing moves from local raw records into `source/trajectory/` except through `export_trajectory.py` and Ali's review (§16.5). Nothing is committed automatically.

### 16.2 Guarantees

**Guaranteed:**

- CSVs, UI views, answers and free-form context are built only from validated objects.
- Unmasked images can't reach the API.
- Text recognized by OCR during detection is held in memory only: never logged, cached, exported, committed or sent anywhere (§3 item 12).
- `check --strict` fails on unreviewed trajectory files (§16.5), and the normal `check` fails on structural and privacy problems.

**Not guaranteed:**

- Complete removal of personal information from a masked image: detection is best-effort (§8.7).
- A schema-valid string may still contain personal text.
- A raw response that failed validation may contain anything.
- Free-form questions contain whatever the user types.
- Development transcripts may contain local paths or pasted content.

Human review before publication is therefore mandatory.

### 16.3 Runtime Gemini interaction log (`source/logs/llm_calls.jsonl`, local)

`interaction_log.py` is the single writer. One JSON line per **attempt**, plus cache events:

| Field | Content |
|---|---|
| `record_id`, `parent_record_id` | UUID; parent for repairs, retries and re-extractions |
| `run_id`, `bill_request_id`, `bill_id` | Batch, UI-session or evaluation run; all requests for one bill share `bill_request_id` |
| `kind` | `extraction`, `schema_repair`, `provider_reextraction`, `freeform`, `poc`, `evaluation`, `cache_hit` |
| `attempt` | 1–3 within a request |
| `stage` | Implementation stage label from `--stage` or `PEARLSENSE_STAGE` (empty in normal use) |
| `timestamp_start`, `timestamp_end`, `latency_ms` | UTC ISO-8601 |
| `model_requested`, `model_version_reported` | Configured ID; the version string the SDK response reports, when it provides one |
| `sdk_version` | Installed `google-genai` version |
| `prompt_name`, `prompt_version`, `prompt_sha256` | From the prompt file header and content |
| `rendered_prompt` | The exact text sent (local only) |
| `response_schema_sha256`, `generation_settings` | Schema hash, temperature, MIME type |
| `original_sha256`, `masked_sha256`, `redaction_entry_sha256`, `mask_count` | Image traceability; never image bytes |
| `cache_key`, `cache` | `hit` or `miss` |
| `outcome` | `ok`, `transient_error`, `validation_failed`, `blocked`, `model_error` |
| `error_class`, `http_status`, `error_message` | Truncated; no secrets |
| `quota_details` | HTTP 429 only, else `{}`. Per `QuotaFailure` violation: `quotaId`, `quotaMetric` and `quotaDimensions` (string keys and values, truncated to 120 characters, at most 8 violations and 10 dimensions), plus `retry_delay_seconds` when the provider gave one. Never the raw error body or any other detail; for diagnosis only, it does not change how an error is classified or retried |
| `finish_reason` | As reported |
| `usage` | Prompt, output and total token counts, as reported in the response's usage metadata |
| `raw_response_text` | Exact text returned (local only) |
| `validation_errors` | Sanitized: field path and error type only |
| `git_commit`, `git_dirty`, `app_version` | Code traceability |

Retries, repairs and failed attempts are recorded exactly like successful ones. API keys are never logged. Writing the record must never be skipped on an error path: use `try/finally`.

### 16.4 Development interaction records

- **Planning (`trajectory/design/`).** The architecture and specification conversation is exported by Ali from the chat application as text, without image attachments. Raw exports are stored first in `source/logs/dev_raw/design/`, then sanitized into `design/`. The coding agent never writes or reconstructs this content; it only runs the sanitizer on files Ali provides.
- **Coding agent (`trajectory/coding-agent/stage-NN/`).**
  - `NN` is the stage label from §20 (`00`, `1a`, `1b`, `2` … `11`). Stage `00` also holds the repository-setup records: `setup-NN-<slug>.prompt.md` (verbatim) and `setup-NN-<slug>.outcome.md` (an agent-written summary, labelled as such, not a verbatim record). They are kept unchanged.
  - `prompt.md`: the **verbatim** instructions Ali gave the coding agent for that stage. The agent saves them at the start of the stage. Every later instruction in the stage is appended verbatim with a timestamp: corrections, debugging requests, review requests and test requests. Instructions are never paraphrased.
  - `sessions/`: sanitized copies of the coding-agent session transcripts for that stage, covering implementation, debugging, code review and testing.
    - Claude Code stores session transcripts locally (commonly under `~/.claude/projects/`). Locate them rather than assuming the path.
    - Copy the relevant files to `source/logs/dev_raw/coding-agent/`, then sanitize.
    - Each sanitized file is named `<date>-<type>-<short-id>.md`, where type is `implementation`, `debugging`, `code-review` or `testing`.
  - Significant AI-assisted interactions outside the coding agent (e.g. a separate chat used for debugging) are exported the same way, or recorded as a gap entry if they weren't kept.
- **`trajectory/INDEX.md`:** one row per record, with these columns:
  - `id`, `date`, `type` (design / implementation / debugging / code-review / testing / evaluation / runtime-export / gap);
  - `stage`;
  - `file`;
  - `source` (where the raw record came from);
  - `prompt_versions` (where relevant);
  - `git_commit`;
  - `status` (`sanitized-pending-review` / `reviewed`);
  - `reviewed_by`, `reviewed_on`.
- **`trajectory/README.md`:** explains the layout, the record types, how to follow a bill's interaction history through `bill_request_id`, and how prompt versions map to `prompts/CHANGELOG.md` and Git tags.

### 16.5 Sanitization and review (`export_trajectory.py`)

Subcommands:

- **`api [--run <run_id> | --all]`** → `trajectory/api/calls.jsonl`.
  - Keeps every metadata field in §16.3.
  - For successful extraction and repair attempts, includes the validated object re-serialized from Pydantic, not the raw text.
  - For failed attempts, includes the outcome, error class and sanitized validation errors, but not the raw text.
  - Includes `rendered_prompt` for extraction and schema-repair records: the template plus sanitized errors. That text contains no bill data.
  - Free-form questions stay in the local, git-ignored log only (owner decision of 2026-12-06): `llm_calls.jsonl` keeps them, and the export excludes `rendered_prompt` and the answer for free-form records, since they contain user-typed questions. Reviewed, redacted excerpts may be added by hand to `api/reviewed_freeform.md`.
  - Prints the counts of included and excluded items.
- **`transcript <raw file> --stage NN --type <type>`** → `coding-agent/stage-NN/sessions/`.
  - Removes image blocks and base64 data.
  - Replaces absolute paths with `<repo>`/`<home>`.
  - Redacts secret patterns (API-key formats, `KEY=value` lines from `.env`, bearer tokens) and any challenge identifier values found.
  - Marks every redaction `[REDACTED:<reason>]` and keeps everything else verbatim.
- **`design <raw file>`** → `design/`, with the same rules.
- **`check`** (normal mode) scans `source/trajectory/` and exits non-zero on structural and privacy problems:
  - image or base64 data;
  - secret patterns;
  - absolute home paths;
  - `raw_response_text` fields;
  - a file with no `INDEX.md` row (`INDEX.md`, `README.md` and `.gitkeep` are exempt), an `INDEX.md` row whose file is missing, or an invalid status value.
  - Records with status `sanitized-pending-review` are listed as warnings and do not fail this mode.
- **`check --strict`** runs every normal check and also exits non-zero if any `INDEX.md` row, gap rows included, is not `reviewed`. It runs at stage 11 and before submission.

`export_trajectory.py` writes or updates the `INDEX.md` row with status `sanitized-pending-review`. **Ali reviews each file** and sets `reviewed`. Only then is it committed. No automated agent may mark a record `reviewed`.

### 16.6 Repository check

`tests/test_trajectory.py` runs the normal `export_trajectory.py check` logic against `source/trajectory/` and tests `--strict` on fixtures. Together with `test_repo_hygiene.py`, it MUST pass before any commit that touches `source/trajectory/`. Pending records do not fail it. `check --strict` on the real tree is a stage 11 and pre-submission gate.

### 16.7 README documentation

The README has an **"AI interaction records"** section explaining:

- where the prompts, runtime records and development records are;
- how they are versioned and linked (stage, prompt version, run ID, `bill_request_id`, Git commit);
- what was sanitized and why;
- any gap entries.

---

## 17. Configuration, security and repository hygiene

`source/.env.example`:

```bash
MODEL_PROVIDER=google
MODEL_NAME=<Gemini model ID pinned after evaluation>
GEMINI_API_KEY=your-api-key-here
MAX_IMAGE_SIDE=3072
PEARLSENSE_STAGE=
```

- `config.py` is the only module reading the environment. It validates values at start-up and raises `ConfigError` with the variable name.
- API keys are never logged, displayed or committed.

`.gitignore` (repository root) MUST include at least:

```
.env
**/.env
source/.cache/
source/logs/
source/.masked/
source/data/challenge/
.venv/
venv/
__pycache__/
*.pyc
.pytest_cache/
.mypy_cache/
.ruff_cache/
.DS_Store
demo/raw/
```

**Committed:** source code, prompts and their changelog, templates, `redaction.json`, ground-truth JSON, eval reports, UI QA screenshots (masked only), the sanitized and reviewed trajectory, `source/docs/SPEC.md`, `source/docs/IMPLEMENTATION_PROMPT.md`, and the generated `output/*.csv`.

**Never committed:** challenge images (A4 approved: not committed; O5 is still open), masked bill images (outside UI screenshots), `.env`, raw logs, raw transcripts, the cache, downloaded website files.

`tests/test_repo_hygiene.py` (skipped outside a Git checkout) asserts:

- no tracked `.env`;
- no tracked file under `source/data/challenge/`, `source/logs/`, `source/.cache/` or `source/.masked/`;
- no tracked `*.png`/`*.jpg`/`*.jpeg` outside `source/tests/fixtures/` and `source/eval/ui/screenshots/`.

---

## 18. Testing and evaluation

### 18.1 Tooling

`pytest`, `ruff check`, `ruff format --check` and `mypy` (strict for all modules except `app.py`) MUST pass before each stage's commit. Unit tests make no network calls; the Gemini client is mocked.

### 18.2 Unit tests (minimum)

- **schemas:** valid and invalid examples; amount strings (`"1,243"`, `"Rs 5"` and floats rejected); unknown keys; `payment_cell`/`payment` consistency.
- **gemini_schema:** only supported keywords; no `$defs` or `pattern`; all properties required.
- **prompts:** every prompt file has a valid header; its content hash matches the latest `CHANGELOG.md` row for its version.
- **redaction:**
  - Masked pixels are all `(0, 0, 0)`; pixels outside the boxes are unchanged.
  - The original file hash and image object are unchanged.
  - Fail-closed cases each assert **zero** Gemini calls via a mocked client: missing entry, unreviewed, hash mismatch, dimension mismatch, out-of-bounds/empty/inverted/non-integer box, unknown reason, OCR unavailable, OCR error or timeout, preview not approved.
  - An unconfigured upload makes zero calls whatever flags are passed.
  - A reviewed empty entry passes with mask count 0.
  - `extract()` rejects anything but `RedactedImage`.
  - Previews write only to `source/.masked/`.
  - A preview or a proposed entry is never a `RedactedImage`; `require_redacted` rejects it, and `extract()` makes zero calls for it.
  - Detection never produces `reviewed: true`; approval needs the explicit action; changing a region withdraws it; a session approval is not written to `redaction.json`.
  - Proposed entries and records contain no recognized text.
  - Configuration audit, when local data is present: every challenge image has a reviewed entry matching its hash and dimensions.
- **pii_detect:**
  - The rule layer on plain strings with invented values: GPS pairs, phone numbers, national IDs, emails, labelled identifiers, names and addresses, and long digit runs are detected; amounts, units, readings, dates, tariff codes and load figures are not.
  - Box merging, 4 px padding and clipping to the image.
  - The OCR wrapper with a mocked `pytesseract`: missing binary, an OCR error and a timeout each raise `RedactionError`, and an empty result from a failed run is not treated as clean.
  - A smoke test on a synthetic image with invented text, skipped with a clear message when the Tesseract binary is absent.
  - The module imports no network or Gemini client.
- **interaction log** (mocked client):
  - A 429 followed by success writes two linked records with outcomes `transient_error` and `ok`.
  - An invalid then repaired response writes an `extraction` record (`validation_failed`) and a `schema_repair` record with `parent_record_id`.
  - A provider mismatch writes a `provider_reextraction` record.
  - A cache hit writes a `cache_hit` record referencing the original.
  - A raised exception still writes its record.
  - No API key appears in any record.
- **trajectory:** `transcript` sanitization removes images, base64, home paths and key patterns, and marks redactions; `api` export excludes raw text and free-form content; normal `check` passes with pending records and fails on a missing INDEX row, a secret pattern, a home path or image data; `check --strict` also fails on an unreviewed record.
- **cache:** the key changes with the image, original, redaction entry, model, prompt, schema, preprocessing version or `MAX_IMAGE_SIDE`.
- **provider:** mapping; match; mismatch then retry; persistent mismatch (prefix exported, exit 2); unknown prefix.
- **level1:** key order; types; nulls; empty lists; JSON writer cases (§11.1) with round-trip; the A1 mapping function.
- **normalize:** label formats `Sep25`, `SEP25`, `APR-25`, `Aug 25`, `08/26` and bare `Sep`; the KE year walk; two-column ordering; W12.
- **checks:** every check against real printed values (§13.3), including the C8 flag on LESCO_0001.
- **calculations/answers:** every question on fixtures, plus null months, KE 3-row payments, a partial season, an illegible tier date, Q5 zero and negative baselines, Q8 printed 0 vs blank vs unreadable vs partial, and Q12 with an installment and adjustments.
- **exporter:** verification catches a reordered row, an empty cell, an altered question and a wrong key order.
- **repo_hygiene.**

### 18.3 Ground truth

- **Training:** `tests/ground_truth/train/<bill_id>.json` in the internal schema for all 5 training bills. Ali drafts the values by hand from the local images (§3 item 7); the agent supplies only the empty template and validation. **Ali verifies every field.** Unreadable values are `null`. The guide's KE anchor values (labelled KESC_0008 in the guide; see §4.2, H6, O1) are asserted as anchors for KESC_0008 only after Ali has verified them against the local image. Net-metering expectations belong to KESC_0004.
- **Test (decision 14):** created only after the extraction prompt is frozen and tagged `prompt-v1`; used once for the final report. Findings go to the README's known limitations, never back into prompts.
- **Prompt freeze (decision 24):** extraction prompts (`extraction`, `schema_repair`) are frozen and tagged `prompt-v1` before any test-set evaluation or test-set batch run. After that, code defects may be fixed (each recorded in the commit message and the stage report), but no prompt is changed because of test-bill results. A defect found after the freeze that only a prompt change could fix is listed in the README's known limitations.
- Ground-truth files contain billing values only.

### 18.4 Metrics (`evaluate.py --gt <dir> --model <id> --runs N`)

These metrics follow the O2 working assumption (§21.3): per-field exact match, unconfirmed by the organizers.

Each scored slot gets exactly one outcome:

| Outcome | Ground truth | Prediction |
|---|---|---|
| correct value | value | same value |
| correct null | null (or empty list) | null (or empty list) |
| missed | value | null |
| wrong | value | different value |
| invented | null | value |

- **Slots:**
  - The **16 scalar Level 1 fields** per bill are one slot each.
  - Charge and tax lines: each ground-truth line is one slot, matched as a multiset of (type, amount). An unmatched ground-truth line pairs with an unmatched predicted line of the same type as wrong; otherwise it counts as missed. Leftover predicted lines are extra invented slots. Two empty lists count as one correct-null slot.
  - Extension fields (history per month key, payment_cell, fuel adjustment, late tiers, registers) are scored the same way and reported separately.
- **Equality:** Decimal value equality (`1678.5` = `1678.50`); dates and strings exact.
- **Field accuracy** = (correct values + correct nulls) ÷ (ground-truth slots + invented extras), always shown next to the five counts.
- **Breakdowns:** per model, per utility, and per field group (identity and dates, readings, charges, taxes, totals and payables, history, fuel adjustment, late tiers). With N > 1, list the fields whose value varies between runs.
- **Traceability:** reports in `eval/reports/` include the `run_id`, model, prompt versions and Git commit, so every number links to its interaction records.
- **Model selection ranking:** (1) fewest invented, (2) fewest wrong + missed Level 1 slots, (3) stability, (4) quota use and latency. Results are reported as measured. No hard acceptance threshold until A3 is decided with the baseline in view. Local OCR for extraction (not the PII detection of §8.5) is reconsidered only if both models fail on a field group OCR could plausibly fix.
- **Coverage gap:** no training bill uses the old LESCO layout, and the clean IESCO template appears in training only as a low-resolution screenshot.
- **Level 2 review:** the 60 training answers (5 × 12), generated from ground truth, are reviewed by Ali against the bills before the test batch run.

### 18.5 UI tests and visual QA

- Unit tests for `components.py`: every component escapes dynamic text (an injected `<script>` renders as text); badge and banner variants render the right label and icon text; formatting helpers (`PKR 1,234.56`, `September 2025`) are correct.
- Unit tests for `theme.py`: every token has a value; `styles.css` uses only defined variables; a contrast calculator verifies ≥ 4.5:1 (text) and ≥ 3:1 (large text and UI boundaries) for the declared text/background pairs.
- Streamlit `AppTest` (`streamlit.testing.v1`) smoke tests, with the pipeline mocked:
  - the app starts;
  - each page renders its empty state;
  - a mocked `BillResult` renders the overview, details and Q&A;
  - a mocked `RedactionError` renders the blocked state with Extract disabled;
  - the review step: Extract stays disabled until Approve, and changing a region withdraws the approval;
  - a mocked batch report renders the verification summary.
- Manual visual QA checklist (recorded in `eval/ui/README.md`): screenshots per §15.9, a keyboard walkthrough, narrow-width check, and a check that no default Streamlit chrome is visible.

---

## 19. README and final submission

`source/README.md` MUST contain:

1. Overview of PearlSense AI and the pipeline.
2. Runtime version (exact) and setup: venv, `pip install -r requirements.txt` (and `requirements-dev.txt` for tests), and the Tesseract system install with its version.
3. **Dataset setup:** download the challenge bundle from the challenge site; place the bills in `source/data/challenge/{train,test}/bills/`; templates are already in `source/data/templates/`. Record the template SHA-256 values.
4. **Redaction workflow:** detection, preview, correction and approval (`--detect`, `--preview --grid`, `--approve` and the UI review step); why the gate exists; the detection limitations (§8.7).
5. Exact commands: the app, the batch, tests and linting, `evaluate.py`, `export_trajectory.py`.
6. **AI usage:**
   - Models and APIs: Gemini model ID(s) via the Gemini API free tier.
   - Services: none beyond the Gemini API.
   - Coding tools: Claude (planning) and Claude Code (implementation).
   - Write "none" for any unused category.
7. **AI interaction records** (§16.7).
8. **Data use:** the Gemini free-tier terms and human review, the masking approach and its limits (§8.7), the date the terms were read, and the disclosure of the planning-time image inspection (§3 item 10).
9. Key design decisions (§21.1), including the UI design system (brand-token sources, fonts and licensing, accessibility checks). Known limitations: the free-form arithmetic limitation, the best-effort PII detection limits (§8.7), KE's 3-month payment history, the old LESCO layout's absence from training, pending decisions, and any final evaluation findings.
10. Output verification results and exit codes.
11. The demo video or its link.

**Final checklist (guide §9.1 plus project criteria):**

- Both CSVs were generated by the solution and pass verification (10 and 120 rows, original order, no empty cells).
- The app starts from the README commands and covers the §7.1 flow.
- The UI acceptance criteria (§15.9) are met, with screenshots in `eval/ui/screenshots/`.
- README with setup, commands, AI usage and AI interaction records.
- `.env.example` present; no keys, secrets or `.env` committed; no challenge images committed.
- `source/prompts/` complete and versioned; `source/trajectory/` complete, sanitized, every INDEX row `reviewed`, and `export_trajectory.py check --strict` passes.
- A3 decided or recorded as unset. The README states the O2 per-field scoring rule as an unconfirmed assumption, not as the organizers' rule.
- Ali has approved the push; the repo is public (or the ZIP has been checked) and the last commit on `main` is the intended one. Nothing is pushed without that approval.
- The demo (optional) plays and is ≤ 3 minutes.
- Submitted before Sunday 6 December 2026, 11:59 PM PKT.

---

## 20. Implementation stages

Each stage is one or more focused commits. Every commit needs passing tests, lint and type checks.

Every stage also MUST:

- save its verbatim instructions to `trajectory/coding-agent/stage-NN/prompt.md` at the start, and append later instructions verbatim;
- sanitize the stage's session transcripts into `sessions/` at the end, with `INDEX.md` rows marked `sanitized-pending-review`.

| Stage | Scope | Done when | Gate |
|---|---|---|---|
| 0 | Foundation: layout, `config.py`, errors, `.env.example`, `pyproject.toml`, pinned requirements, `.gitignore`, templates copied into `data/templates/`, README skeleton, repo hygiene test. **Record structure:** `prompts/` with headers and `CHANGELOG.md`, `trajectory/` (README, INDEX, folders), `interaction_log.py`, and `export_trajectory.py` with `transcript`, `design` and `check` | Tooling runs; nothing private tracked; trajectory tests pass | |
| 1a | Redaction. **Gate and detection, built:** `redaction.py`, registry, approval validation, fail-closed checks, `RedactedImage`; `pii_detect.py` (Tesseract and regex rules), preview and proposal types, approval bound to a region-set hash, `--init/--detect/--preview/--grid/--approve`, the extended reason list, tests with synthetic fixtures and mocked OCR | All redaction and detection tests pass; proposed entries and previews generated for the 15 images on Ali's machine | **Ali installs Tesseract; reviews each masked preview, corrects it and approves it (`reviewed: true`)** |
| 1b | Proof of concept on masked KESC_0004 through `interaction_log.py` | `eval/poc.md`; exit criterion met; POC records in the log | **Ali confirms the Gemini terms were read; key and limits checked** |
| 2 | `schemas.py` complete; `level1.py` (projection, JSON writer, approved A1/A2 defaults) | Schema, Gemini-schema and Level 1 tests pass | |
| 3 | Training ground truth drafted by Ali (the agent supplies the template and validation) | Drafts committed | **Ali drafts and verifies each file** |
| 4 | `imaging.py`, `extractor.py` (retries, repair, cache), prompts `extraction` and `schema_repair` v1, `export_trajectory.py api` | One masked training bill extracts, validates and logs all attempts; interaction-log tests pass | |
| 5 | `evaluate.py`; baseline (N = 1); prompt iterations (each a version bump with a changelog row); model pinned; tag `prompt-v1` | Eval report committed with run IDs | |
| 6 | `normalize.py`, `checks.py`, provider rule | Tests pass | |
| 7 | `calculations.py`, `answers.py` (Q1–Q12, facts table) | Tests pass; 60 training answers reviewed | |
| 8 | `pipeline.py`, `exporter.py`, `run_batch.py`; test-set batch | Verification passes; exit code reviewed | **All test images have approved entries; A3 decided or recorded as unset** |
| 9a | UI foundation: brand-token extraction with evidence (`brand-reference.md`), `theme.py`, `.streamlit/config.toml`, `assets/styles.css`, `components.py` with tests, app shell and navigation | Tokens sourced; component and contrast tests pass; the shell renders with no default Streamlit chrome | **Ali signs off any UNVERIFIED brand value** |
| 9b | Screens and states: dashboard and upload, redaction review and approval, progress, overview, details and history chart, Q&A with `answer_freeform` and `freeform` prompt v1, batch results and export; all §15.5 states; AppTest smoke tests; screenshots | §15.9 acceptance criteria met | |
| 10 (optional) | Test ground truth; final evaluation | Report committed | After `prompt-v1` only |
| 11 | README, final `export_trajectory.py api` run, design-conversation export (provided by Ali), trajectory review, final batch, clean-clone check, public GitHub setup and push, demo (optional) | Final checklist complete; `check --strict` passes | **Ali reviews and approves every trajectory file, and approves the push** |

UI work (9a/9b) and the AI interaction records are mandatory, not optional.

**Priority when time is short:** extraction, validation, both CSV exports, tests, the README and a functional, polished UI come first.

**Cut first, in this order:**

1. Optional evaluation runs: stage 10, N = 3 stability runs and extra prompt iterations.
2. Extensive screenshot testing: only the minimum set in §15.9.3 is required.
3. Demo polish: the demo video is optional.

**Never dropped:** the privacy gate, the AI interaction records, everything guide §7.1 and §9.1 require, the UI acceptance criteria as reduced in §15.9.3, and the README AI-usage, records and data-use sections.

---

## 21. Decisions

### 21.1 Agreed decisions

| # | Decision |
|---|---|
| 1 | One internal extraction model holds every field Level 1 and Level 2 need |
| 2 | Level 1 JSON is a projection of the validated internal model, in the exact official schema |
| 3 | Direct Gemini multimodal extraction; local OCR (Tesseract) is used only to locate PII for masking, never to produce extraction values |
| 4 | Gemini API free tier, no Cloud Billing; terms checked before any image is sent; only masked images are sent |
| 5 | Strict schema allowlisting with local Pydantic validation as the authority |
| 6 | Meter registers kept individually; aggregate readings never fabricated |
| 7 | D1: history window = 12 months before the bill month, current month excluded |
| 8 | D2: Q7 reports season totals and monthly averages |
| 9 | D3: Q10 uses same month last year with a 3-month-average cross-check; no arbitrary threshold |
| 10 | D4: Q11 averages available printed bills, disclosing arrears limits and sample size; no balance reconstruction |
| 11 | D5: Q12 answers both interpretations; no hypothetical tariff calculation |
| 12 | D6: Q9 uses the current month plus the two before it |
| 13 | Arithmetic checks flag discrepancies and never overwrite printed values |
| 14 | Test-bill ground truth is used for final evaluation only, never for prompt tuning |
| 15 | Batch and UI share extraction, validation and answering logic |
| 16 | Source code lives under `source/` |
| 17 | Mandatory local masking with Pillow; regions are proposed automatically by local detection (Tesseract OCR and regex rules) and approved by a person after viewing the masked preview, with manual correction only where needed; fail closed; originals never sent and never committed |
| 18 | Every image sent needs an approved redaction entry; approval of the displayed masked preview is the review; no other confirmation, flag or setting bypasses it; an empty entry only after the preview is confirmed |
| 19 | Visible consumer numbers, reference IDs and meter identifiers are masked, including fragments; only billing information extraction needs is preserved |
| 20 | The UI is a primary quality focus: a premium enterprise design following the live 10Pearls visual identity (sourced tokens, not guessed), built only with Streamlit, custom CSS and reusable Python components; the UI acceptance criteria (§15.9) are part of acceptance |
| 21 | A complete, organized, reviewable record of AI-assisted development is kept: versioned runtime prompts, every runtime interaction attempt logged locally, verbatim development prompts and transcripts per stage, deliberate sanitization and human review before anything is committed, and no fabricated or reconstructed records |
| 22 | No agent inspects challenge images; mask drafting is automatic and local, while review, approval, correction and ground-truth drafting are manual and local; the earlier planning-time inspection is disclosed (§3 items 7 and 10) |
| 23 | `export_trajectory.py check` allows pending reviews but enforces structural and privacy checks; `check --strict` requires every record reviewed (§16.5) |
| 24 | Extraction prompts are frozen before test-set evaluation; code defects may be fixed, prompts are not tuned on test results (§18.3) |
| 25 | **Superseded by decision 27 (2026-12-05).** The upload limitation to pre-reviewed images is removed; detection limitations are stated instead (§8.7, §15.6) |
| 26 | The sidebar has four destinations; progress and overview are Dashboard states (§15.3) |
| 27 | Automatic local redaction: Tesseract OCR, regex PII rules and Pillow masking propose regions; the user approves or corrects the masked preview; only approved masked images reach Gemini; the fail-closed gate stays; no fallback to an unredacted image; no additional model or external service; OCR is not used for extraction; limitations documented honestly (§3, §8.5 to §8.7) |

### 21.2 Redaction decisions R1 to R7 (approved 2026-12-05)

Decisions of 2026-12-05 (Ali): the provisional defaults for A1, A2, A4, A6 and A7 are **approved**. A3 stays provisional until the training evaluation. Approved defaults stay isolated in one function or constant, marked `# DECISION <ID>`, covered by a test and listed in the README, so they can change in one place if the O2 scoring assumption (§21.3) is ever contradicted. A3 is marked `# PENDING A3`. Before the final test-set batch run, A3 MUST be decided with the training baseline in view, or the README MUST state that no threshold was set.

| ID | Question | Default | Status |
|---|---|---|---|
| A1 | IESCO/LESCO new-template charges mapping | energy = Total Electricity Charges; subsidy = −Subsidies; total_charges = Net Electricity Charges; FPA separate | Approved 2026-12-05 |
| A2 | Level 1 readings with several registers | `null`; all registers kept internally | Approved 2026-12-05 |
| A3 | Model acceptance threshold | Metrics first; decide after the training baseline | Accepted 2026-12-06 (Ali): `gemini-3.5-flash-lite` is the final model, based on 97.1% Level 1 accuracy (102 of 105 slots, after the LESCO_0006 arrears correction) against owner-prepared training ground truth |
| A4 | Challenge images in the public repo | Not committed | Approved 2026-12-05 |
| A6 | Q11 includes the current bill? | Excluded | Approved 2026-12-05 |
| A7 | Numeric handwriting over printed values | Left unmasked as reviewed exceptions; identifying handwriting masked | Approved 2026-12-05 |
| R1 | Persistence of approvals | The 15 challenge images are approved once by Ali and committed as coordinates and hashes; upload approvals are session-only and never written | Approved 2026-12-05 |
| R2 | OCR language data | English only; add Urdu (`urd`) only if Ali wants Urdu names detected, at a cost in install size and speed | Approved 2026-12-05 |
| R3 | Correction mechanism in the UI | Remove-region buttons and coordinate fields with the grid overlay; no drawing component and no new UI dependency | Approved 2026-12-05 |
| R4 | Meter-photo overlays | No automatic photo segmentation; the reviewer adds one box over the whole photo panel | Approved 2026-12-05 |
| R5 | Approver identity | Persisted entries keep `reviewed_by == "Ali"`; a session approval is in memory and labelled "session user"; coding agents never write `reviewed: true` | Approved 2026-12-05 |
| R6 | Tesseract installation and tests | Ali installs it (Homebrew) and the version is recorded in the README; tests that need the binary skip when it is absent; the clean-clone check documents the install | Approved 2026-12-05 |
| R7 | Binding approval to the region set | Record a hash of `regions` at approval and reject a reviewed entry whose hash differs, so editing regions after approval needs a new approval | Approved 2026-12-05 |

### 21.3 Organizer questions (not blocking)

| ID | Question |
|---|---|
| O1 | Guide §5.5/§6.2 label KESC_0008, and the earlier planning notes attributed those values to KESC_0004. The user's local review (2026-12-05, H6) found that KESC_0004 is the net-metering bill, which is consistent with the guide's label. Still open: is the full reference JSON available? |
| O2 | How is Level 1 scored? **Closed on 2026-12-05 as a working assumption (UNCONFIRMED by the organizers):** each Level 1 field is scored on its own by exact match against the organizer's reference, as measured in §18.4 (Decimal value equality, exact dates and strings; charge and tax lines as a multiset of type and amount), with the approved A1 and A2 defaults. This is our planning assumption, not the organizers' rule, and no README or report may present it as one. No organizer question is pending for O2 and no gate waits on one. If a different rule is ever published, the isolated `# DECISION A1` and `# DECISION A2` functions change, not the architecture. |
| O3 | How is Level 2 scored? |
| O4 | What trajectory format is expected? |
| O5 | May challenge images be redistributed? |
| O6 | May the demo show a (masked) challenge bill publicly? |
| O7 | What does history status `EX` mean? |
| O8 | May the app use the 10Pearls logo or other trademarked brand assets, or only the color and typography identity? |

### 21.4 Assumptions to prove

| ID | Assumption | Proven in |
|---|---|---|
| P1 | The model accepts the generated schema via `response_json_schema` | Stage 1b |
| P2 | Free-tier availability and limits cover the call budget | Before 1b |
| P3 | Amounts come back as printed digit strings, with nulls and valid enums | Stage 1b |
| P4 | 3072 px keeps small print legible (IESCO_0002, IESCO_0004) | Stage 5 |
| P5 | Model IDs come from the live list | Stages 1b, 5 |
| P6 | The Urdu FPA month is read reliably | Stage 5 |
| P7 | The free-form prompt stays within the provided facts | Stage 9b |
| P8 | Masks remove no required billing information | Stage 1a review, stage 5 evaluation |
| P9 | The live site's brand colors and fonts can be extracted from its CSS or computed styles, and the fonts are usable under their licence (or an equivalent open font is documented) | Stage 9a |
| P10 | Custom CSS on the pinned Streamlit version can remove default chrome and apply the design system with `data-testid` overrides kept to one block | Stage 9a |
| P11 | The SDK response exposes token usage and a model version string for logging | Stage 1b |
| P12 | Coding-agent session transcripts can be located and exported from the local machine | Stage 0 |

### 21.5 Change control

Any change to §3, §16.1, §21.1, the Level 1 mapping, the question rules, the UI acceptance criteria or the module structure requires Ali's explicit approval and an entry in a "Change log" section appended to this file.

### 21.6 Implementation decisions (stage 2)

Choices made while implementing §11 and §13.3 where the specification left the detail open. They are advisory-check or mapping rules, never changes to printed values, and each can be revised in one place. Ali approved recording them on 2026-12-05. The code that implements them cites these IDs.

| ID | Decision | Where | Known limitations |
|---|---|---|---|
| I1 | **Subsidy sign.** The A1 `subsidy` line is always negative: `-abs(Subsidies)`, whichever sign the model returned. Check N1 compares Total Electricity Charges against the **magnitude** of Subsidies. A subsidy printed as 0 or absent gives no line. **Canonical sign in the stored fields:** `printed_totals.subsidies` is also kept negative (the bill prints the magnitude without a sign), and the training ground truth stores it that way, for example `"-3332"` for a printed 3332. | `level1._map_disco_new_template`, `checks._n1` | The printed sign of Subsidies is not kept in Level 1, so a bill that prints a debit under "Subsidies" would still become a negative line. N1 cannot detect a wrong sign, only a wrong magnitude. The rule follows the guide (subsidies are negative) and was not checked against bill images, which no agent may open. |
| I2 | **N3 terms.** N3 adds Current Bill, Arrears, Installment, Adjustments, W.E credit, Lock-open credit and Total FPA **as printed, with their printed signs**; a blank term counts as 0. It then compares that sum with Grand Total and Grand Total with Payable within. N3 is n/a when Current Bill or Grand Total is not printed. | `checks._n3` | The sign convention for the credit and adjustment lines on the new template is unverified. If a credit prints as a positive amount that the bill subtracts, N3 flags a consistent bill. A flag means "review this bill", not "the extraction is wrong". Ali can confirm the convention from his reviewed ground truth; nothing in the code or specification depends on it. |
| I3 | **L1 reconciliation.** L1 runs two independent comparisons and reports each: (a) LESCO charges total + Govt charges total = Payable within; (b) Current Bill + Total FPA = Payable within. Each runs only when all its values are printed. The result is a flag if either flags. | `checks._l1` | Rule (b) is taken literally from §13.3. If the old layout's Current Bill already includes the fuel adjustment (the LESCO and Govt totals in §13.3 do include it), rule (b) flags a consistent bill while rule (a) passes. Only one old-layout bill is in the test set and none in training, so there is no evidence on which reading is right. Read the check detail, which names the failing comparison, before treating an L1 flag as an extraction fault. |

Layout detection (also decided here): a non-KE bill is the IESCO/LESCO new template when it prints Total Electricity Charges (`ExtractedBill.is_disco_new_template`); LESCO old layout is detected by the printed LESCO and Govt charge totals (`is_lesco_old_layout`).

---

## Change log

| Date | Change | Approved by |
|---|---|---|
| 2026-12-05 | Version 1.1: consolidated specification, including the UI design system (§15) and AI interaction records (§16) | Ali |
| 2026-12-05 | Version 1.2: no agent inspection of challenge images and disclosure of earlier planning-time inspection (§3, decision 22); two-mode trajectory `check` (§16.5, §16.6, §18.2, decision 23); prompt-freeze policy (§18.3, decision 24); upload limitation (§3, §15.4, §15.6, decision 25); four sidebar destinations (§15.3, decision 26); A1, A2, A4, A6, A7 approved and A3 kept provisional (§21.2); O2 default (§21.3); reduced screenshot set and cut order (§15.9.3, §20); push gate and `main` branch (§2.5, §19, §20) | Ali |
| 2026-12-05 | §3 item 10 corrected: Claude Web inspected challenge bill images, including images with visible identifying details; the exact set cannot be reliably established from the available record | Ali |
| 2026-12-05 | §3 item 7 clarified: the no-inspection restriction applies to AI assistants and coding agents, not the application's Gemini pipeline (items 1 to 9 govern it); stale pending/provisional wording replaced for approved A1, A2, A4 and A6 (§11.2, §11.5, §12.2 Q11, §17, §20 stage 2); A3 stays provisional | Ali |
| 2026-12-05 | O2 resolved as a documented working assumption, labelled unconfirmed by the organizers: per-field exact match with the approved A1 and A2 defaults (§21.3, §18.4, §19 checklist). Superseded in part by the closure entry below, which removes the open organizer question | Ali |
| 2026-12-05 | O2 closed completely: removed the 'O2 asked' conditions from the §19 checklist and the stage 8 gate (and from IMPLEMENTATION_PROMPT §4 and stage 8); reworded the A1 and §21.2 text that depended on an organizer answer. The per-field rule stays labelled an unconfirmed assumption. New §21.6 records implementation decisions I1 (subsidy sign), I2 (N3 credits and adjustments), I3 (L1 reconciliation) with known limitations | Ali |
| 2026-12-05 | §7.3, §8.1 and §11 aligned with the implementation: `NormalizedBill` also holds `register_kind`, `late_tiers` and `flags`; `project` returns `Level1Bill` (`.to_dict()` for the dict) and `failed_bill` is named; boxes are half-open; `exceptions` is optional; `numeric_annotation_over_printed_value` is an allowed exception reason (exceptions only). The superseded O2 change-log wording was corrected | Ali |
| 2026-12-05 | Version 1.3, decision 27: automatic local redaction with Tesseract OCR, regex PII rules and Pillow masking, approved by the user from a masked preview; the fail-closed gate is kept; no fallback to unredacted images. Updated §2.4, §2.5, §2.6, §3 (items 2, 4 to 7, 11, 12), §5.1 to §5.4, §6, §8 (new §8.5 to §8.7, extended reasons, CLI), §9.9, §15.4 to §15.6, §16.2, §18.2, §18.5, §19, §20 and §21.1 (decisions 3, 17, 18, 22, 25 superseded, 27). Pending decisions R1 to R7 added to §21.2. The detection limitations replace the upload limitation | Ali |
| 2026-12-05 | Decisions R1 to R7 approved with their defaults. Implemented stage 1a: `pii_detect.py` (Tesseract OCR, coordinate-aware rules), proposed regions, corrections, region-set hash binding, and the `--init`, `--detect`, `--preview [--grid]` and `--approve` commands. Real OCR not yet run on this machine (Tesseract not installed) | Ali |
| 2026-12-05 | Ali confirmed the Gemini free-tier data-use conditions (§3 item 8). Added `schemas.gemini_response_schema()`, `imaging.preprocess`, `cache.py` key helpers, `CACHE_DIR` and `gemini_client.py` (stage 1b preparation). No image sent; `eval/poc.md` records model discovery. Free-tier limits are not exposed by the API and are for Ali to record | Ali |
| 2026-12-05 | Froze `extraction-v1` (§9.2, §9.5) with its changelog row, before any API request; `MODEL_NAME` set to the listed ID `gemini-3.8-flash` for the proof of concept (§9.9, still unproven) | Ali |
| 2026-12-05 | `extraction-v1` Core Rule 5 aligned with decision A7 (§9.2 item 4): clearly readable bill-relevant handwritten numbers are kept; handwriting that obscures a printed value gives null with `handwriting_present`, a stamp that obscures one gives null with `stamp_overlaps_values`; identifying handwriting and non-bill annotations are ignored. Two earlier drafts are recorded in `prompts/CHANGELOG.md` as superseded and were never used for a request | Ali |
| 2026-12-05 | §9.10 fallback 1 applied: `gemini_response_schema()` is now compact (about 5.4 KB: no descriptions, titles, patterns or array limits) after the first real request was rejected with HTTP 400 "too many states" (a first attempt had failed with a transient 503). Local models, the `extraction-v1` prompt and its hash are unchanged | Ali |
| 2026-12-05 | §7.1 `Label` pattern widened to `^[A-Za-z0-9\p{P} +]{1,60}$` after the first real response failed strict validation on a tax label containing one ASCII punctuation character outside the old allowlist. Any Unicode punctuation is now accepted; control characters, symbols such as `<`, `>`, `=` and `$`, odd blanks, empty text, non-ASCII letters and labels over 60 characters are still rejected. The Gemini schema, the `extraction-v1` prompt and all other validators are unchanged | Ali |
| 2026-12-05 | KE bill identity corrected as a user-reviewed finding (§4.1, §4.2, new H6, §11 current-bill note, §18.3, O1): KESC_0004 is the net-metering bill (user-provided transcription of the masked preview: bill month Jun-26, Customer Type NM, Net Metering Benefit −114,640.13, current-month charges 45,570.25, not verified by an AI agent); the earlier KESC_0004 (standard) and KESC_0008 (net-metering) descriptions were unreliable. KESC_0008's description is reduced to the guide's own anchors, marked unverified. Filenames and bill IDs are unchanged; the extraction prompt, schemas and registry are unchanged. No AI agent inspected the image | Ali |
| 2026-12-05 | Production pipeline added (§5.1, §9.4 to §9.7, §13.1, §13.2): `extractor.py` (cache with re-validation on read, bounded transient retries, one schema repair), `pipeline.py` (`process_bill`, `process_folder`, provider rule with one cache-bypassing re-extraction) and the first real `schema_repair-v1` prompt (recorded in `prompts/CHANGELOG.md`). `extraction-v1` and the compact provider schema are unchanged. Built and tested with mocked provider responses only. |
| 2026-12-05 | §9.6 transient retries now honour the provider's requested delay (`Retry-After` header, then `RetryInfo.retryDelay`), with the 2 s and 4 s exponential backoff as the fallback. Attempts stay bounded at 3 per request. The provider's delay is honoured as given, with no cap of our own. |
| 2026-12-05 | §9.6 final retry behaviour: provider delays are honoured without a cap of our own (3 attempts, 2 s and 4 s fallback when no usable delay), and an explicit daily-quota 429 (structured `QuotaFailure` details naming a per-day quota) raises `ModelError` at once instead of sleeping. Tested with synthetic errors only. |
| 2026-12-05 | Batch runner and CSV export implemented (§12, §14): `calculations.py` and `answers.py` (deterministic Q1 to Q12 from the validated bill, no model call), `exporter.py` (template reading, `level1.csv` and `level2.csv` writing in template order, re-read verification that reports problems without quoting values), `run_batch.py` (exit codes 0, 1 and 2, local run report with statuses, check IDs, versions and hashes only, optional `--pace` seconds between bills) and `BillResult.answers` (the unreadable answer for failed bills, §13.4). Tested with synthetic bills and mocked responses only; the batch has not been run on real bills. |
| 2026-12-05 | Stage 08 audit fixes (§12 Q4 and Q8, §13.2, §13.4, §14): Q4 never hides a printed surcharge behind a null payable; atomic CSV publication with earlier pairs retired as `*.stale`; unexpected per-bill exceptions logged and contained; a failed provider re-extraction keeps the first extraction as `provider_mismatch`; expected bills from both templates, and a missing result or empty run exits 1; 10 and 120 rows enforced independently of the templates; verification reports unknown question IDs; Q8 wording for a missing history row | Ali |
| 2026-12-05 | §13.3 K3 credit balances: when Current Bill + Previous Dues is zero or negative, a printed payable that is zero (±1) or equals that sum (±1) passes, and any other payable flags; a positive balance keeps the ±1 comparison with the payable. Found on the KESC_0004 training extraction, where a credit exceeded the current charges; a review of the extraction and the check logic found no extraction fault | Ali |
| 2026-12-05 | §16.3 `quota_details`: sanitized HTTP 429 diagnostics (quota ID, metric, dimensions, retry delay) added to the interaction log after a first LESCO_0001 request was classed as a daily quota while later bills succeeded; classification and retry behaviour unchanged | Ali |
| 2026-12-05 | §3 item 13 records a limited image-inspection exception (approved masked previews of IESCO_0004, KESC_0004 and KESC_0008, to resolve evaluation discrepancies only). §11.3 states the KE `printed_totals` mapping: `Electricity Charges` maps to `total_electricity_charges`; `Electricity Charges for current month` does not map to `net_electricity_charges` because it includes taxes. Training ground truth updated to match | Ali |
| 2026-12-05 | §21.6 I1 now states the canonical normalized sign for `printed_totals.subsidies` (negative; the printed magnitude carries no sign). IESCO_0004 ground truth `printed_totals.subsidies` set to `"-3332"` to match. KESC_0004 `net_electricity_charges`, `import_export_registers` and `net_metering_label` stay absent from the ground truth (import registers only are printed; no connection heading is printed). KESC_0008 late tiers left unchanged: the Due Date box amounts are unlabelled | Ali |
| 2026-12-05 | §11.3 states the KE late-tier rule for the training ground truth: tiers come only from labelled amounts, and the unlabelled Due Date box "Till <date> Rs.<amount>" lines are not recorded. The KESC_0004 until tier (ending 2026-07-13) was removed from the ground truth accordingly | Ali |
| 2026-12-06 | §15.1: UI follows the owner-approved design handoff based on the 10Pearls Design System (Indigo). | Ali |
| 2026-12-06 | Stage 10e owner decisions. OCR detection is assistive only; review and approval remain the control and zero detections never skip review (§5.4, §8.6, §8.7, README privacy: three steps plus "Detection can miss meter numbers or photos; review exists for that"). Free-form questions stay in the local, git-ignored log only (§16.3). Level 2 decimals always show 2 places (§12.1; Q4, Q3, Q12 and "it is" wording rules). `MODEL_NAME` allowlist and the final model `gemini-3.5-flash` (§9.9; replaces the earlier `gemini-3.8-flash`). `freeform-v2` prompt (plain answers). | Ali |
| 2026-12-06 | Stage 10f: final and default model is `gemini-3.5-flash-lite` (§9.9); the earlier model can no longer be selected; units and percentages keep 1 decimal and only PKR amounts show 2 (§12.1); Q4 uses the printed surcharge when it is within 1 of the computed one; privacy card wording approved. | Ali |
| 2026-12-06 | `SPEC.md` and `IMPLEMENTATION_PROMPT.md` moved from the repository root to `source/docs/` (references updated; the root keeps README.md, output/, scripts/, demo/ and source/). | Ali |
| 2026-12-06 | The packaging script moved to `source/scripts/`, and the organizer bundle is read from `Challenge - 001/` at the repository root (`config.CHALLENGE_DIR`) by the app, batch, evaluation and proof-of-concept scripts; `source/data/challenge/` is no longer used. | Ali |
| 2026-12-06 | A3 accepted: `gemini-3.5-flash-lite` is the final model, based on 97.1% Level 1 accuracy against the owner-prepared training ground truth (report `eval/reports/747c14ba-797b-449b-b5ee-aedea8b3cc93.md`; the first run's report, before the LESCO_0006 correction, measured 101 of 104); §21.2 updated. | Ali |
| 2026-12-06 | Ground-truth correction (owner-verified on the bill, Ali): `tests/ground_truth/train/LESCO_0006.json` `arrears` set to 39411 (printed as 39,411; current bill 5,501 + arrears 39,411 = payable 44,912), replacing null. The evaluation exclusion for that slot is removed; training answers regenerated. Level 1 re-scored 102 of 105 (97.1%), Level 2 48 of 60 (80.0%). | Ali |
