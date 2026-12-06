# PearlSense AI

PearlSense AI is an entry for the 10Pearls App Challenge 001 (Utility Bill Decoder). It reads Pakistani electricity bills (K-Electric, LESCO, IESCO) from images, extracts non-identifying billing details, and answers questions about each bill.

> **Status: complete for submission.** The app, the batch command, the pipeline and the evaluation tools are built and tested. The authoritative design is [SPEC.md](docs/SPEC.md); a factual summary is in [eval/implementation-report.md](eval/implementation-report.md).

## Overview

One pipeline serves both the batch command and the UI: decode, redact (mandatory), extract with Gemini, validate, check, normalize, project Level 1, answer Q1 to Q12 in code. The model reads the bill; deterministic Python does all arithmetic and answer wording. The model never does arithmetic and never writes the 12 standard answers.

## Setup

- Python 3.12.
- Dependencies are pinned exactly in `requirements.txt` (runtime) and `requirements-dev.txt` (adds pytest, ruff and mypy). Key versions:

| Package | Version |
|---|---|
| streamlit | 1.68.0 |
| google-genai | 3.7.0 |
| pydantic | 2.14.4 |
| pillow | 13.0.0 |
| pytesseract (Python wrapper) | 0.3.13 |
| python-dotenv | 1.2.4 |
| altair (Streamlit dependency) | 6.3.0 |
| pytest | 9.2.0 |
| ruff | 0.17.6 |
| mypy | 2.4.1 |

```bash
cd source
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt     # runtime only: requirements.txt
cp .env.example .env                    # then set MODEL_NAME and GEMINI_API_KEY
```

`.env` is ignored by Git. `.env.example` lists every variable the code reads, with placeholders only.

**Model.** The model is read from `MODEL_NAME` in `.env` and must be one of:

| `MODEL_NAME` | |
|---|---|
| `gemini-3.5-flash-lite` | **final model, default** (used when `MODEL_NAME` is empty) |
| `gemini-3.5-flash` | allowed |
| `gemini-3.1-flash` | allowed |
| `gemini-3.1-flash-lite` | allowed |

The app, the batch command, Q&A and `evaluate.py` share one settings loader (`config.load_settings`). The active model is shown in the status pill, printed at start-up, recorded in every log line and shown in the batch summary. Any other value stops the app, the batch command, Q&A and the evaluation scripts at start-up with a message that lists these names. The final `output/level1.csv` and `output/level2.csv` must all come from one model, `gemini-3.5-flash-lite`. The model name is part of every cache key, so changing it never reuses another model's answers. If today's free limit runs out, wait for the reset the app shows; do not mix models in one set of CSVs.

**Tesseract.** The Python wrapper is pinned in `requirements.txt`, but the OCR engine is a system program: install it with `brew install tesseract` (macOS) or `sudo apt install tesseract-ocr` (Linux); English data only. Verified version: Tesseract 5.5.5 with leptonica 1.87.0 (checked 2026-12-05). Without it, detection stops with an error and nothing is sent; tests that need the binary are skipped.

### Challenge folder

The organizer bundle is not in this repository. Unzip it at the repository root as `Challenge - 001/` (git-ignored). This is the single place the app, `run_batch.py`, `evaluate.py` and the Batch page read bills from (`config.CHALLENGE_DIR`).

```text
pearlsense-ai/
├── Challenge - 001/      <- unzip the organizer bundle here (gitignored)
│   ├── train/bills/      5 training bills
│   └── test/
│       ├── bills/        10 test bills
│       └── csv/          the organizer's level1.csv and level2.csv
├── output/               <- level1.csv and level2.csv are written here
└── source/
    ├── data/templates/   <- organizer CSV templates (committed copies)
    └── scripts/          <- package_submission.py
```

The committed templates' SHA-256 values:

| File | SHA-256 |
|---|---|
| `level1.csv` (header `bill_id,json`, 10 rows) | `60e35aa8b4f40c907b2f315026fe27d24996c67214f1fe5cd431996eacf1c314` |
| `level2.csv` (header `bill_id,question_id,question,answer`, 120 rows) | `81a3c770561452d9a1fe5587c9538fafe13ea4b1a9d2ab874ff4c66a260607ec` |

## How to run

```bash
cd source
source .venv/bin/activate
streamlit run app.py                    # the app: Decode a bill, Results, Batch
python run_batch.py                     # both CSVs for the challenge test bills, into ../output
python run_batch.py --bills DIR --out DIR   # another folder (the app's Batch page is fixed to the test set)
python evaluate.py                      # Level 1 report on the training bills, written to eval/reports/
```

In the app: choose a bill, review the masked preview and approve it, read the five result tabs (overview, questions, Level 1 JSON, checks, history) and ask a question. The Batch page builds both CSVs from the test set and verifies them against the organizer templates before offering a download. It needs a Gemini API key in `.env` and Tesseract for masking.

## Reproducing the outputs

From a fresh clone, with the Gemini key and Tesseract installed (Setup above):

1. Put the organizer bundle in place as `Challenge - 001/` at the repository root.
2. Propose masks: `python redaction.py --detect "../Challenge - 001/test/bills"`. The committed `data/redaction.json` already holds approved entries for the 15 challenge images (coordinates and hashes only, no text); an entry is valid only while the image's SHA-256 and size match, so a different file needs a new entry and a new approval. Detection never approves anything.
3. Review and approve each bill that has no valid entry: `python redaction.py --preview --bills "../Challenge - 001/test/bills" --grid`, then `python redaction.py --approve BILL_ID --bills "../Challenge - 001/test/bills"` (it shows the preview and asks you to type the bill id).
4. Run `python run_batch.py`. It writes `../output/level1.csv` and `../output/level2.csv` and verifies them against the templates. Extractions are cached per image, prompt, schema and model, so a repeat run makes no requests.
5. From the repository root, `python source/scripts/package_submission.py --check` runs the checks only; without `--check` it builds `dist/submission.zip`.

## Privacy and redaction

The gate in `redaction.py` and the registry `data/redaction.json` let an image reach Gemini only through a `RedactedImage`, which needs an approved entry (`"reviewed": true`, `"reviewed_by"`, a `reviewed_on` date), a matching original SHA-256 and matching dimensions. Any missing, pending or invalid entry fails closed. `pii_detect.py` (local Tesseract OCR and coordinate-aware rules) proposes regions; an approval is bound to a hash of the exact region set, so changing regions invalidates it.

1. Local detection finds likely personal details and masks them on a copy; the original is never modified or committed.
2. You review the masked preview and approve it, or add or remove regions.
3. Only the approved masked image is sent to Gemini.

This is the privacy text shown in the app (owner-approved wording, 2026-12-06):

- **Private by design.** Your bill is masked on this computer, and you approve the masked preview before anything is sent.
- Detection runs on this computer and can miss things such as handwriting, stamps or meter photos. Check the preview and draw over anything missed.
- Only the approved masked image is sent to the Gemini API free tier, where Google may use submitted content to improve its products and human reviewers may read it.
- If detection is unavailable, the image is blocked and never sent.

Detection is assistive only. Review and your approval are the control: a bill with zero detections still goes through review and approval. It is practical PII reduction, not guaranteed detection (SPEC §8.7).

```bash
python redaction.py --init DIR              # skeleton entries (never overwrites)
python redaction.py --detect DIR            # propose regions locally; entries stay unreviewed
python redaction.py --preview --bills DIR [--grid]   # write masked previews (grid shows coordinates)
python redaction.py --approve BILL_ID --bills DIR    # shows the preview, then you type the bill id
```

There is no flag that approves without that typed confirmation.

## Results

Model `gemini-3.5-flash-lite`, final run of 2026-12-06. Full report: [eval/reports/747c14ba-797b-449b-b5ee-aedea8b3cc93.md](eval/reports/747c14ba-797b-449b-b5ee-aedea8b3cc93.md).

**Training bills (5), scored against owner-prepared ground truth.** The organizers provided no answer key. Ali drafted `tests/ground_truth/train/*.json` by hand from the local images, and `ground_truth.py` validates each file (SPEC §18.3; records `trajectory/coding-agent/stage-11` to `stage-13`). `eval/training_answers.csv`, the 60 Level 2 reference answers, is generated by `training_answers.py` from that ground truth with no model call (`trajectory/coding-agent/stage-15`).

| Bill | Level 1 correct | Level 2 exact match |
|---|---|---|
| IESCO_0004 | 94.7% (18 of 19) | 8 of 12 |
| KESC_0004 | 100% (25 of 25) | 10 of 12 |
| KESC_0008 | 96.0% (24 of 25) | 11 of 12 |
| LESCO_0005 | 94.4% (17 of 18) | 8 of 12 |
| LESCO_0006 | 100% (18 of 18) | 11 of 12 |
| **All** | **97.1% (102 of 105)** | **80.0% (48 of 60)** |

Level 1 counts a field as correct when it matches exactly or is correctly null. Level 2 is a strict exact-string match against the expected answers, which are generated from the owner-prepared ground truth with the current answer code; the remaining mismatches reflect extraction differences (see Known limitations), so a different wording or an extra clause counts as a miss even when the figures agree. The extension fields (history, late tiers, fuel adjustment and the other internal fields) score 91.8% (274 correct, 196 correctly null, 10 missed, 7 wrong, 25 invented of 512); overall 92.7%.

**Test bills (10, batch run)**: 10 read, 0 failed, both files verified. Check flags per bill:

| Bill | Flags |
|---|---|
| IESCO_0002 | C7 |
| IESCO_0003 | C4 |
| IESCO_0005 | C4 |
| KESC_0002 | C1 |
| KESC_0003, KESC_0005, KESC_0006 | none |
| LESCO_0001 | C8 |
| LESCO_0002 | C1, C8 |
| LESCO_0008 | C1, C8, N3, L1, L2 |

Gemini requests: 11 in the final training run (8 extraction attempts, 3 of which needed a schema repair) and none for the test bills, whose extractions were already cached for this model (10 cache hits). There is no scored test-set reference here, so test accuracy is not measured.

## Commands

```bash
cd source
python -m pytest                        # tests
python -m ruff check .                  # lint
python -m ruff format --check .         # formatting
python -m mypy .                        # types (strict, except app.py)
python export_trajectory.py check       # trajectory structure and privacy checks
python export_trajectory.py check --strict   # also requires every record reviewed
```

## Project structure

| Path | Role |
|---|---|
| `app.py`, `components.py`, `theme.py`, `assets/` | Streamlit app (pages Decode a bill, Results, Batch, Privacy), reusable components, design tokens, the one stylesheet |
| `ui_flow.py`, `errors.py` | UI session state and flows; the error catalogue (titles, locks, batch summaries) |
| `run_batch.py`, `evaluate.py`, `ground_truth.py`, `training_answers.py` | Batch CLI, training evaluation, ground-truth validation, the 60 training answers |
| `pipeline.py`, `extractor.py`, `gemini_client.py`, `cache.py` | One bill or folder end to end; Gemini calls with retries, repair and cache; the SDK wrapper; cache keys |
| `schemas.py`, `normalize.py`, `checks.py`, `level1.py` | Strict data models, month and register normalization, arithmetic checks, Level 1 projection |
| `calculations.py`, `answers.py` | Pure numeric functions and the deterministic Q1 to Q12 answers, plus the free-form Q&A |
| `redaction.py`, `pii_detect.py`, `imaging.py` | Approval gate and masking, local PII detection, image decode and resize |
| `exporter.py`, `interaction_log.py`, `export_trajectory.py` | Template reading and CSV writing, the local interaction log, trajectory export and checks |
| `config.py` | Environment, model allowlist, paths and typed errors |
| `prompts/` | Versioned Gemini prompts and `CHANGELOG.md` |
| `data/templates/`, `data/redaction.json` | Organizer CSV templates; approved mask regions and hashes |
| `tests/`, `eval/`, `docs/`, `scripts/`, `trajectory/` | Tests and ground truth; reports, UI checklist and implementation report; SPEC; `package_submission.py`; AI interaction records |

## AI usage

- **Models and APIs:** Google Gemini API, free tier, through `google-genai`. The final model is `gemini-3.5-flash-lite` (allowed list above); prompts are versioned in `prompts/CHANGELOG.md`. The Q&A box sends the question plus validated bill values as text, never an image.
- **Services:** none beyond the Gemini API.
- **AI coding tools:** Claude (planning, in the chat application) and Claude Code (implementation).
- **Local OCR:** Tesseract, used only to find personal information for masking. It is never used to extract bill values.
- **Not used:** ready-made invoice extraction services, any external OCR or PII service, any other model provider.

## AI interaction records

The prompts, runtime records and development records are kept as described in [trajectory/README.md](trajectory/README.md):

- reusable runtime prompts in `prompts/`, versioned in `prompts/CHANGELOG.md`;
- runtime Gemini interactions logged locally by `interaction_log.py`, exported in sanitized form to `trajectory/api/`;
- planning conversations and coding-agent prompts and sessions under `trajectory/`, indexed in `trajectory/INDEX.md`.

Raw logs and transcripts stay in `source/logs/` and are never committed. Records are sanitized before commit; each has a review status in `trajectory/INDEX.md`.

## Data use

- The Gemini API free tier is an unpaid service. Google's terms say submitted content may be used to improve its products and may be read by human reviewers, and tell users not to submit sensitive or personal information to unpaid services. **Terms confirmation:** Ali confirmed acceptance of the current Gemini API free-tier data-use conditions on 2026-12-05, before any bill image was sent.
- What is masked, reviewed and sent is described once, under [Privacy and redaction](#privacy-and-redaction). In short, only the masked, resized PNG and the prompt text leave this computer; originals, previews, OCR text and the registry never do. The API key stays in `source/.env` (git-ignored) and is never logged. Full requests and responses are logged locally in `source/logs/` and are never committed.
- **Disclosure:** during earlier planning, Claude Web inspected challenge bill images, including images with visible identifying details, before the masking gate and `redaction.py` existed. The exact set of images inspected cannot be reliably established from the available record. No further inspection of challenge images by any AI assistant or coding agent is allowed.

## Key design decisions and known limitations

Decisions are listed in SPEC §21.1; the planning discussion, with the alternatives considered and the reasons, is summarized in [trajectory/design/architect-chat-summary.md](trajectory/design/architect-chat-summary.md). The main ones:

- Gemini vision with a JSON schema, one call per bill, validated locally with Pydantic (Decimal end to end, at most one schema repair); no OCR for values.
- Level 2 answers come from deterministic code, not the model; arithmetic checks flag differences and never overwrite printed values.
- Mandatory local masking with a person approving the preview; detection is assistive only.
- Gemini free tier, allowed models only; final model `gemini-3.5-flash-lite`. One model for all CSVs.
- A cache keyed on image, prompt, schema and model hashes.
- Streamlit with the 10Pearls design system; three pages (Decode a bill, Results, Batch).
- A3 (model acceptance): accepted by Ali on 2026-12-06 (SPEC §21.2); `gemini-3.5-flash-lite` is the final model, based on 97.1% Level 1 accuracy on the training bills. O2 (how Level 1 is scored) is treated as per-field exact match, a working assumption **unconfirmed by the organizers**. Defaults A1, A2, A4, A6 and A7 (owner approval of 2026-12-05 recorded in SPEC §21.2) are marked in code with `# DECISION <ID>`. Implementation decisions I1 to I3 (subsidy sign, N3 and L1 check conventions) are in SPEC §21.6.

### Known limitations

- **LESCO_0008's output is the least certain of the test bills.** It raises five flags (C1 late-payment tiers, C8 fuel-adjustment reference units, N3, L1, L2). Its `charges` hold a single energy line (PKR 1,601.56) and `taxes` is empty although `total_taxes` is 308.44, so the line items do not explain the printed totals (`current_bill` 1,910, `payable_after_due_date` 2,051). The CSVs are never edited by hand.
- **Lite misreads on charge lines.** The Lite model sometimes misreads individual charge or tax lines; the arithmetic checks (C4, N3, L1, L2) catch many of these as flags, but a flag does not correct the value. IESCO_0003 and IESCO_0005 are flagged C4.
- **Credit and net-metering bills.** A credit balance is shown as "Nothing to pay" or "PKR N credit" in the UI and stays signed in the CSV and JSON; net-metering bills may have no single units figure, and aggregate readings are left null when several registers are printed (A2).
- **OCR limits.** Detection can miss meter numbers, photos, handwriting and stamps, and rules can mask billing figures; review is the control.
- **Free-tier quota.** A daily limit stops a run; the app locks and shows the reset time, finished bills stay cached, and the run resumes from the cache.
- **Level 2 strictness.** The 80.0% exact match is a strict string comparison; extra or reworded clauses count as misses.
- **Extraction misses on the training bills (9 answers).** Compared with the ground truth, the model sometimes misreads history rows (IESCO_0004 June 2026 bill amount, LESCO_0005 July 2025 units, which changes Q2, Q6, Q7, Q8 and Q11), late tiers (IESCO_0004 tier split, KESC_0008 "after" tier labelled as "until", KESC_0004 tier end date) and the fuel adjustment reference month (IESCO_0004). The answers follow the extraction, so these show up as Level 2 mismatches; the prompt is frozen and not tuned on them.
- **IESCO_0002: the August 2025 history row was not extracted** (it is printed over the table header), so only 11 of 12 history months are used and check C7 flags the bill. Q2, Q5 and the other history answers use 11 months. The extraction prompt is frozen and not changed for a test-bill result (SPEC §18.3).

## Troubleshooting

The app shows only a title and one sentence for a failure. The detail is in the local log (`source/logs/llm_calls.jsonl`
for model calls, and the app's own log lines in the terminal that runs Streamlit).

- **Today's free Gemini limit is used up** (daily quota): the free tier's per-day limit for `MODEL_NAME` is spent. It resets
  at midnight in Los Angeles; Extract, Questions and Batch stay off until then. Set another model in `MODEL_NAME` in
  `source/.env` to continue today.
- **Too many requests** (per-minute limit): wait the seconds shown; the button counts down.
- **Gemini isn't set up correctly** (rejected or missing key): check `GEMINI_API_KEY` in `source/.env`, then restart the app.
- **Can't reach Gemini** (network): check the connection, then try again.
- **Couldn't read this bill** (busy service, empty answer, or an answer that failed validation): try again, or use a
  clearer photo. The log line has the exception type.

## Output verification

`run_batch.py` and the app's Batch page both check the two files against the organizer templates before reporting success: exact headers, the expected bill ids, 10 Level 1 rows and 120 Level 2 rows, and valid JSON with every key. `python source/scripts/package_submission.py --check` (from the repository root) repeats those checks, scans for API-key patterns and non-allowed model names, and without `--check` builds `dist/submission.zip`. The final `output/` files come from one real run with `gemini-3.5-flash-lite`.

## Demo

[`demo/demo.mp4`](../demo/demo.mp4) (about 3 minutes). Recorded with Playwright; narrated with macOS text-to-speech.
