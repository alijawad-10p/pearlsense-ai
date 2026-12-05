# PearlSense AI

PearlSense AI is an entry for the 10Pearls App Challenge 001 (Utility Bill Decoder). It will read Pakistani electricity bills (K-Electric, LESCO, IESCO) from images, extract non-identifying billing details, and answer questions about each bill.

> **Status: complete for submission, demo pending.** The app (Streamlit), the batch command, the pipeline and the evaluation tools are built and tested. The authoritative design is [SPEC.md](docs/SPEC.md); a factual summary of what exists is in [eval/implementation-report.md](eval/implementation-report.md).

## Overview

One pipeline serves both the batch command and the UI: decode, redact (mandatory), extract with Gemini, validate, check, normalize, project Level 1, answer Q1 to Q12 in code. The model reads the bill; deterministic Python does all arithmetic and answer wording. The model never does arithmetic and never writes the 12 standard answers.

## How to run

```bash
cd source
source .venv/bin/activate
streamlit run app.py                    # the app: Decode a bill, Results, Batch
python run_batch.py                     # both CSVs for the challenge test bills, into ../output
python run_batch.py --bills DIR --out DIR   # another folder (the app's Batch page is fixed to the test set)
python evaluate.py                      # Level 1 report on the training bills, written to eval/
```

In the app: choose a bill, review the masked preview and approve it, read the five result tabs (summary, Level 1 JSON, questions, checks, history) and ask a question. The Batch page builds both CSVs from the test set and verifies them against the organizer templates before offering a download. Needs a Gemini API key in `.env` and, for masking, Tesseract (see below).

## Runtime and setup

- Python **3.12.16** (`/opt/homebrew/bin/python3.12` on the development machine).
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

The app, the batch command, Q&A and `evaluate.py` share one settings loader (`config.load_settings`). The active model is shown in the status pill, printed at start-up, recorded in every log line and shown in the batch summary. Any other value stops the app, the batch command, Q&A and the evaluation scripts at start-up with a message that lists these names. The final `output/level1.csv` and `output/level2.csv` must all come from one model, `gemini-3.5-flash-lite`. The model name is part of every cache key and every line of `logs/llm_calls.jsonl`, so changing it never reuses another model's answers, and the status pill shows it. If today's free limit runs out, wait for the reset the app shows; do not mix models in one set of CSVs.

## Dataset setup

The challenge bundle is not in this repository. Download it from the challenge site and place the bills in:

```text
source/data/challenge/train/bills/
source/data/challenge/test/bills/
```

Both folders are ignored by Git. The organizer templates are already committed in `source/data/templates/`. Their SHA-256 values, recorded in stage 0:

| File | SHA-256 |
|---|---|
| `level1.csv` (header `bill_id,json`, 10 rows) | `60e35aa8b4f40c907b2f315026fe27d24996c67214f1fe5cd431996eacf1c314` |
| `level2.csv` (header `bill_id,question_id,question,answer`, 120 rows) | `81a3c770561452d9a1fe5587c9538fafe13ea4b1a9d2ab874ff4c66a260607ec` |

## Redaction workflow

**Built:** the gate in `redaction.py` and the registry `data/redaction.json` (coordinates and hashes only; the committed copy is `{}`, so a clean checkout blocks every image, and an image passes only through its own approved entry). An image can be sent only through a `RedactedImage`, which needs an approved entry (`"reviewed": true`, `"reviewed_by": "Ali"`, a `reviewed_on` date), a matching original SHA-256 and matching dimensions. Any missing, pending or invalid entry fails closed. Boxes are half-open pixel boxes `[x0, y0, x1, y1)` on the EXIF-oriented original.

**Also built (stage 1a, SPEC §8.5 to §8.7):** `pii_detect.py` (local Tesseract OCR plus coordinate-aware rules) proposes the regions, `redaction.py` adds proposals, corrections, a preview that can never be sent, and an approval bound to a hash of the exact region set (changing regions after approval invalidates it). A person approves the result. OCR detection on the actual challenge bills has not been run or validated; the tests use synthetic images and mocked OCR, plus one synthetic real-Tesseract smoke test.

1. Local detection finds likely personal details and masks them on a copy; the original is never modified or committed.
2. You review the masked preview and approve it, or add or remove regions.
3. Only the approved masked image is sent to Gemini.

Detection can miss meter numbers or photos; review exists for that.

The app's privacy card says the same in three bullets (owner-approved wording, 2026-12-06):

- **Private by design.** Your bill is masked on this computer, and you approve the masked preview before anything is sent.
- Detection runs on this computer and can miss things such as handwriting, stamps or meter photos. Check the preview and draw over anything missed.
- Only the approved masked image is sent to the Gemini API free tier, where Google may use submitted content to improve its products and human reviewers may read it.
- If detection is unavailable, the image is blocked and never sent.

Detection is assistive only. The review step and your approval are the control: a bill with zero detections still goes through review and approval, and nothing is sent without them.

**Tesseract setup (decision R6).** The Python wrapper is pinned in `requirements.txt`, but the OCR engine is a system program. Install it with `brew install tesseract` (English data only, decision R2). Verified version: Tesseract 5.5.5 with leptonica 1.87.0, English and OSD data (checked 2026-12-05). Without it, `--detect` stops with an error and nothing is written; tests that need the binary are skipped.

```bash
python redaction.py --init DIR              # skeleton entries (never overwrites)
python redaction.py --detect DIR            # propose regions locally; entries stay unreviewed
python redaction.py --preview --bills DIR [--grid]   # write masked previews (grid shows coordinates)
python redaction.py --approve BILL_ID --bills DIR    # shows the preview, then you type the bill id
```

There is no flag that approves without that typed confirmation.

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


## AI usage

- **Models and APIs:** Google Gemini API, free tier, through `google-genai`. The final model is `gemini-3.5-flash-lite` (allowed list above); prompts are versioned in `prompts/CHANGELOG.md`. The Q&A box sends the question plus validated bill values as text, never an image.
- **Services:** none beyond the Gemini API.
- **AI coding tools:** Claude (planning, in the chat application) and Claude Code (implementation).
- **Local OCR:** Tesseract, used only to find personal information for masking (stage 1a). It is never used to extract bill values.
- **Not used:** ready-made invoice extraction services, any external OCR or PII service, any other model provider.

## AI interaction records

The prompts, runtime records and development records are kept as described in [trajectory/README.md](trajectory/README.md):

- reusable runtime prompts in `prompts/`, versioned in `prompts/CHANGELOG.md`;
- runtime Gemini interactions logged locally by `interaction_log.py`, exported in sanitized form to `trajectory/api/`;
- planning conversations and coding-agent prompts and sessions under `trajectory/`, indexed in `trajectory/INDEX.md`.

Raw logs and transcripts stay in `source/logs/` and are never committed. Only sanitized records that the project owner has marked `reviewed` are committed.

## Data use

- The Gemini API free tier is an unpaid service. Google's terms say submitted content may be used to improve its products and may be read by human reviewers, and tell users not to submit sensitive or personal information to unpaid services. **Terms confirmation:** Ali confirmed acceptance of the current Gemini API free-tier data-use conditions on 2026-12-05, before any bill image has been sent.
- Images are masked locally before anything is sent. Only masked images with a reviewed entry may be sent (`gemini_client.py` accepts nothing else). Paid Gemini use is not used.
- **What leaves this computer:** the masked, resized PNG and the prompt text. Originals, previews, OCR text and the registry are never sent. The API key stays in `source/.env` (git-ignored) and is never logged. Full requests and responses are logged locally in `source/logs/` and are never committed.
- **Disclosure:** during earlier planning, Claude Web inspected challenge bill images, including images with visible identifying details, before the masking gate and `redaction.py` existed. The exact set of images inspected cannot be reliably established from the available record. No further inspection of challenge images by any AI assistant or coding agent is allowed.
- **Detection limitation (decision 27):** personal details are meant to be detected automatically on this computer (Tesseract OCR and pattern rules) and masked with Pillow, and you review and approve the masked preview before anything is sent. This is practical PII reduction, not guaranteed detection: handwriting, stamps, text in photos, low-resolution images and unusual formats can be missed, and rules can mask billing information. If detection is unavailable, the image is blocked and never sent. Details are in SPEC §8.7.

## Key design decisions and known limitations

*To be completed.* Decisions are listed in SPEC §21.1. Approved defaults A1, A2, A4, A6 and A7 will be marked in code with `# DECISION <ID>` and listed here. A3 (model acceptance threshold) stays provisional until the training evaluation, and O2 (how Level 1 is scored) is treated as per-field exact match, a working assumption **unconfirmed by the organizers**. Implementation decisions I1 to I3 (subsidy sign, N3 and L1 check conventions) and their limitations are in SPEC §21.6.

### Known limitations

- **IESCO_0002: the August 2025 history row was not extracted.** On this bill the August 2025 row of the Bill History table is printed, but it is overprinted on the table's header line (a printing misalignment), and the model skipped it. Extraction returned 11 of the 12 history months instead of 12, so check C7 (the 12-month history window is complete) flags this bill.
  - **Effect on Level 2 for this bill.** Q2 (highest month in the last 12) and Q5 (comparison with the same month last year) are affected, and so are the other history-based answers: they are computed from 11 months, not 12. Level 1 is otherwise unaffected.
  - **Why it is not fixed.** The extraction prompt is frozen as `prompt-v1`, and the project does not change a prompt because of a test-bill result (SPEC §18.3). The CSV files are never edited by hand, so `output/level1.csv` and `output/level2.csv` keep the extracted result for this bill.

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

`run_batch.py` and the app's Batch page both check the two files against the organizer templates before reporting success: exact headers, the expected bill ids, 10 Level 1 rows and 120 Level 2 rows, and valid JSON with every key. `python ../scripts/package_submission.py --check` repeats those checks, scans for API-key patterns and non-allowed model names, and `python ../scripts/package_submission.py` builds `dist/submission.zip`. The final `output/` files are produced by one real run with `gemini-3.5-flash-lite`.

## Demo

*Optional; to be completed.*
