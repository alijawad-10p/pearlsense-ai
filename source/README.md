# PearlSense AI

PearlSense AI is an entry for the 10Pearls App Challenge 001 (Utility Bill Decoder). It will read Pakistani electricity bills (K-Electric, LESCO, IESCO) from images, extract non-identifying billing details, and answer questions about each bill.

> **Status: foundation, extraction contract and redaction gate built.** Configuration, tooling, the record structure, the strict data models, normalization, Level 1 projection, arithmetic checks and the redaction gate exist. The extractor, evaluation, answers, batch run and UI are not built yet. Sections marked *to be completed* are filled in as stages land. The authoritative design is [SPEC.md](../SPEC.md).

## Overview

One pipeline serves both the batch command and the UI: decode, redact (mandatory), extract with Gemini, validate, check, normalize, project Level 1, answer Q1 to Q12 in code. The model reads the bill; deterministic Python does all arithmetic and answer wording. *To be completed as stages land.*

## Runtime and setup

- Python **3.12.16** (`/opt/homebrew/bin/python3.12` on the development machine).
- Dependencies are pinned exactly in `requirements.txt` (runtime) and `requirements-dev.txt` (adds pytest, ruff and mypy). Key versions:

| Package | Version |
|---|---|
| streamlit | 1.68.0 |
| google-genai | 3.7.0 |
| pydantic | 2.14.4 |
| pillow | 13.0.0 |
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

The gate is implemented in `redaction.py`; the registry is `data/redaction.json` (coordinates and hashes only, currently empty, so every image is blocked). No image may be sent to any model API unless it has a registry entry with `"reviewed": true`, `"reviewed_by": "Ali"` and a `reviewed_on` date, a matching original SHA-256 and matching dimensions. Any missing, pending or invalid entry fails closed. Boxes are half-open pixel boxes `[x0, y0, x1, y1)` on the EXIF-oriented original. The project owner draws the boxes and sets `"reviewed": true` by hand after viewing the masked preview locally. No automated tool sets it, and there is no bypass. *Still to be completed: the `--init`, `--preview` and `--grid` command line and the per-image review checklist.*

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

The app, the batch command and `evaluate.py` are *to be completed* in later stages.

## AI usage

- **Models and APIs:** Google Gemini API, free tier, through `google-genai`. The model ID is pinned after evaluation (*to be completed*).
- **Services:** none beyond the Gemini API.
- **AI coding tools:** Claude (planning, in the chat application) and Claude Code (implementation).
- **Not used:** local OCR, ready-made invoice extraction services, any other model provider.

## AI interaction records

The prompts, runtime records and development records are kept as described in [trajectory/README.md](trajectory/README.md):

- reusable runtime prompts in `prompts/`, versioned in `prompts/CHANGELOG.md`;
- runtime Gemini interactions logged locally by `interaction_log.py`, exported in sanitized form to `trajectory/api/`;
- planning conversations and coding-agent prompts and sessions under `trajectory/`, indexed in `trajectory/INDEX.md`.

Raw logs and transcripts stay in `source/logs/` and are never committed. Only sanitized records that the project owner has marked `reviewed` are committed.

## Data use

- The Gemini API free tier is an unpaid service. Google's terms say submitted content may be used to improve its products and may be read by human reviewers, and tell users not to submit sensitive or personal information to unpaid services. *Date the terms were read: to be completed before the first API call.*
- Images are masked locally before anything is sent. Only masked images with a reviewed entry may be sent. Paid Gemini use is not used.
- **Disclosure:** during earlier planning, Claude Web inspected challenge bill images, including images with visible identifying details, before the masking gate and `redaction.py` existed. The exact set of images inspected cannot be reliably established from the available record. No further inspection of challenge images by any AI assistant or coding agent is allowed.
- **Upload limitation:** only bills that have a reviewed redaction entry can be processed. Any other image is blocked on purpose and is never sent.

## Key design decisions and known limitations

*To be completed.* Decisions are listed in SPEC §21.1. Approved defaults A1, A2, A4, A6 and A7 will be marked in code with `# DECISION <ID>` and listed here. A3 (model acceptance threshold) stays provisional until the training evaluation, and O2 (how Level 1 is scored) is treated as per-field exact match, a working assumption **unconfirmed by the organizers**. Implementation decisions I1 to I3 (subsidy sign, N3 and L1 check conventions) and their limitations are in SPEC §21.6.

## Output verification

*To be completed after the batch run.*

## Demo

*Optional; to be completed.*
