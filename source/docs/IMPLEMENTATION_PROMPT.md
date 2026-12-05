# IMPLEMENTATION_PROMPT.md

You are implementing **PearlSense AI**, Ali Jawad's entry for 10Pearls App Challenge 001 (Utility Bill Decoder). You are working inside the existing `pearlsense-ai` directory, which is the repository root and the submission root. Work directly in this directory. **Never create a nested `pearlsense-ai/` directory.**

The submission deadline is **Sunday 6 December 2026, 11:59 PM PKT**. Work efficiently, but never trade correctness or privacy for speed.

## 1. Source of truth

1. Read `SPEC.md` completely before doing anything else. It is the authoritative specification. Do not rely on memory, assumptions or any other planning notes.
2. If `SPEC.md` and anything else (existing code, README drafts, comments) disagree, `SPEC.md` wins. Report the discrepancy.
3. Do not redesign the architecture, add frameworks, services, databases, agent libraries, OCR engines (other than Tesseract for PII masking, SPEC §8.5) or abstraction layers, or change agreed decisions (SPEC §21.1). Routine engineering choices inside the spec are yours to make without asking: naming, internal helpers, test structure, error messages.
4. **Ask Ali before:**
   - making any material change to the specification;
   - doing anything touching the privacy gate (SPEC §3);
   - resolving a pending decision (SPEC §21.2) differently from its provisional default;
   - any destructive action on existing files or Git history.

## 2. Non-negotiable rules

1. **Privacy gate (SPEC §3).**
   - Never send any image, original or masked, to the Gemini API or any other external model API unless it has an approved redaction entry (`"reviewed": true`, set by an explicit approval action of a person who was shown the masked preview, SPEC §8.6) and Ali has confirmed he has read the current Gemini API terms.
   - Never write `"reviewed": true` into the committed registry, and never add code that sets it without an explicit approval action by a person who was shown the masked preview. Never auto-approve.
   - Never add a bypass, confirmation override, debug flag or environment variable that skips redaction. Never fall back to sending an unredacted image when detection is unavailable or fails: fail closed.
   - Never weaken a fail-closed check.
   - **Never open, view, read or describe a challenge image yourself**: original, masked, preview, or a screenshot containing one (SPEC §3 item 7). This applies to you and any other AI assistant or coding agent; it does not cover the application's own Gemini pipeline, which is governed by the redaction and review rules above. Mask drafting is automatic and local (SPEC §8.5); review, approval, mask correction and ground-truth drafting are manual and local, done by Ali. You supply tooling and work from synthetic fixtures.
   - The earlier planning-time inspection is disclosed in SPEC §3 item 10. Don't add to it.
   - If a task seems to require crossing this gate, **stop and ask**.
2. **No fabricated results.**
   - Never write, edit or "fix" `output/level1.csv` or `output/level2.csv` by hand, or with ad-hoc scripts outside `run_batch.py`.
   - Never invent extraction values, ground-truth values, test results or evaluation numbers.
   - Ground-truth files are drafts until Ali verifies them.
3. **No private data in Git.**
   - Never commit challenge images, masked bill images (except UI screenshots that show masked images only), `.env`, API keys, raw logs (`source/logs/`), raw transcripts, the cache (`source/.cache/`), `source/.masked/` or downloaded website files.
   - Check `git status` and the staged file list before every commit.
4. **Honest reporting.**
   - Report the actual output of tests, lint, type checks and runs.
   - Never claim a check passed unless you ran it in this session and saw it pass.
   - If something couldn't be run, say so and why.
5. **Never manually populate submission outputs.** Both CSVs come only from `python run_batch.py`.
6. **Do not push** to any remote unless Ali asks.
7. **UI design is part of acceptance.** The UI requirements in SPEC §15, including the acceptance criteria in §15.9, carry the same weight as correct CSVs and passing tests. A stage that produces UI isn't complete until its §15.9 criteria are met and evidenced with screenshots.
   - Never guess brand colors or fonts. Source them from the live https://10pearls.com/ site with evidence, or ask Ali.
   - Never introduce React, another frontend framework, a JavaScript build step or a new runtime UI dependency.
   - Never show an unmasked bill image in screenshots, the demo or any committed file.
8. **AI interaction records are a deliverable (SPEC §16).** The challenge requires the trajectory, the AI API prompts and the coding-agent prompts. You MUST build and use the record structure from stage 0. It is not documentation only.
   - **Never fabricate, reconstruct or paraphrase** a conversation or prompt as if it were verbatim. If something wasn't captured, add a *gap* entry to `trajectory/INDEX.md` instead.
   - All runtime Gemini calls go through `interaction_log.py`. Every attempt is recorded, including retries, schema repairs, provider re-extractions, failures and cache hits.
   - Raw logs and raw transcripts stay in `source/logs/` (git-ignored). Only sanitized files produced by `export_trajectory.py` go into `source/trajectory/`, and they are committed only after Ali sets their `INDEX.md` status to `reviewed`. Never mark a record `reviewed` yourself.
   - Every change to a prompt in `source/prompts/` bumps its version and adds a `CHANGELOG.md` row (version, date, stage, reason, content hash).

## 3. Step 0: inspect before changing anything

Repository setup was done before this prompt: the directory structure, the root `.gitignore`, a Git repository on branch `main` with no commits, and the setup records under `source/trajectory/coding-agent/stage-00/`. Verify them; don't recreate them. `git log` fails on a repository with no commits; that is expected.

Run and read the results of:

```bash
pwd
ls -la
git status
git log --oneline -n 20
git remote -v
find . -maxdepth 3 -not -path './.git*' -not -path './.venv*' | sort
python3 --version
which python3 python3.12 python3.11 2>/dev/null
ls -la ~/.claude/projects 2>/dev/null | head
```

Then:

1. Read `SPEC.md` and `IMPLEMENTATION_PROMPT.md`, plus any existing README, code, configuration and tests.
2. Locate the challenge materials. Search the repository and ask Ali for the path if they aren't inside it:
   - the participant guide (`.docx`);
   - `train/bills/` (5 images);
   - `test/bills/` (10 images);
   - `test/csv/level1.csv` and `test/csv/level2.csv`.

   Do not move or modify the originals. Copy the two CSV templates into `source/data/templates/` and record their SHA-256. Bills are used from `source/data/challenge/{train,test}/bills/`: copy them there (git-ignored) or reference the existing location through the CLI arguments.
3. Check that `.gitignore` will exclude the private paths **before** any challenge file is copied into the repository.
4. Locate where this coding-agent tool stores its local session transcripts (SPEC §16.4, P12). Report the path; don't assume it.
5. Write a short **inventory report** covering:
   - what exists;
   - what is worth preserving (with reasons);
   - what conflicts with `SPEC.md`;
   - the Python version available (3.12 is the target; if only another 3.11+ version exists, use it and record it; if older, ask Ali);
   - whether Git is initialised and on which branch;
   - where the challenge materials and the session transcripts are.
6. Preserve existing work that is consistent with the spec. Adapt rather than overwrite. Never delete Ali's files without asking.

## 4. Step 1: one consolidated question to Ali (only if needed)

Send **one** message listing only items that genuinely block you:

- **No questions are open for A1, A2, A4, A6 and A7**: Ali approved their defaults on 2026-12-05 (SPEC §21.2 and Change log). A3 stays provisional until the training evaluation: ask Ali to decide it after the stage 5 baseline. O2 is closed: per-field exact-match scoring is a working assumption, unconfirmed by the organizers (SPEC §21.3). Don't ask the organizers about it, and never present it as their rule.
- **Missing challenge materials or paths**, if not found.
- **Any genuine conflict** between existing work and the spec.

While waiting, you may continue with stages that don't depend on the answer. Implement approved defaults as SPEC §21.2 requires: isolated in one place, marked `# DECISION <ID>` (A3: `# PENDING A3`), tested, and listed in the README. Do not ask about routine engineering choices.

## 5. Stages

Follow SPEC §20. For **every** stage:

1. **Record the instructions first.** Save the verbatim instructions Ali gave you for this stage to `source/trajectory/coding-agent/stage-NN/prompt.md`, with a timestamp. Append every later instruction in the stage verbatim, with a timestamp: corrections, debugging requests, review requests and test requests. Don't paraphrase. Add or update the stage's `INDEX.md` row.
2. State the stage's scope in two or three lines.
3. Implement only that scope, with strong typing (full type hints; `mypy` strict except `app.py`), clear module boundaries (SPEC §6), meaningful typed errors (SPEC §13.4) and safe logging (SPEC §16).
4. Write or extend the tests listed in SPEC §18.2 and §18.5 for that scope. Mock the Gemini client in unit tests; unit tests make no network calls.
5. Run:

   ```bash
   cd source
   python -m pytest -q
   python -m ruff check .
   python -m ruff format --check .
   python -m mypy .
   python export_trajectory.py check
   ```

   Fix failures before moving on. The normal `check` passes with records still `sanitized-pending-review` (it lists them as warnings) and fails on structural or privacy problems. Report the pending records and don't commit those files until Ali reviews them.
6. **Record the sessions.** Copy this stage's session transcript(s) from the local transcript location into `source/logs/dev_raw/coding-agent/`. Then run, once per session type (implementation, debugging, code review, testing):

   ```bash
   python export_trajectory.py transcript <raw-file> --stage NN --type <type>
   ```

   Ask Ali to review the sanitized files and mark them `reviewed`.
7. Check `git status` and confirm no private paths are staged. Commit the code with a clear message (e.g. `stage 1a: redaction module with fail-closed checks`), ending with the attribution line your tooling requires. Commit trajectory files only once they're `reviewed`, in a separate commit (e.g. `trajectory: stage 1a records`).
8. Report:
   - what changed;
   - the exact commands run and their actual results (pass/fail counts);
   - which records were created and their review status;
   - deviations from the spec, if any, with reasons;
   - what's next.

### Stage notes and hard stops

- **Stage 0.**
  - The structure in SPEC §6 and the root `.gitignore` already exist. Check them against SPEC §6 and §17 and create only what is missing.
  - Create `source/requirements.txt` (runtime) and `source/requirements-dev.txt` (adds pytest, ruff, mypy) by installing the latest releases into a fresh venv and pinning exact versions with `pip freeze`.
  - Configure ruff, mypy and pytest in `source/pyproject.toml`.
  - Create `source/.env.example` exactly as SPEC §17 specifies, (the root `.gitignore` already exists; verify it).
  - Write the README skeleton with the dataset-setup, data-use and AI-interaction-records sections.
  - Add `tests/test_repo_hygiene.py`.
  - **Build the record structure:**
    - `source/prompts/` with header-bearing placeholders for `extraction.md`, `schema_repair.md` and `freeform.md`, marked as not yet written, plus `CHANGELOG.md`;
    - `source/trajectory/` with `README.md`, `INDEX.md`, `design/`, `coding-agent/` and `api/`;
    - `interaction_log.py`;
    - `export_trajectory.py` with the `transcript`, `design` and `check [--strict]` subcommands (SPEC §16.5);
    - their tests.
    - Save this stage's prompt (this whole `IMPLEMENTATION_PROMPT.md` invocation plus Ali's message) as `coding-agent/stage-00/prompt.md`, next to the existing `setup-NN-*` records, which stay unchanged.
    - Ask Ali to export the planning conversation from the chat application as text, without images. When he provides it, place it in `source/logs/dev_raw/design/` and run `export_trajectory.py design`. Don't write or reconstruct it yourself.
- **Stage 1a (redaction).**
  - The gate is built: `redaction.py`, the registry, approval validation, `RedactedImage` and the fail-closed checks (commit `8e96b7e`). Do not weaken it.
  - Detection is built (decisions R1 to R7 approved 2026-12-05): `pii_detect.py`, proposals, corrections, region-hash approval and the four commands. Remaining for this stage is Ali's hard stop below. Real OCR was not run by the agent.
  - Add `pii_detect.py` per SPEC §8.5 (Tesseract through `pytesseract`, regex rules, Pillow masking), the preview and proposal types (a preview is never a `RedactedImage` and cannot be sent), approval, and the `--init`, `--detect`, `--preview`, `--grid` and `--approve` commands (SPEC §8.3, §8.6). Extend the reason list per SPEC §8.1. Pin `pytesseract` in the requirements.
  - **Ask Ali to install Tesseract** (the system binary) and record its version in the README. Tests that need the binary skip when it is absent. The rule layer is tested on plain strings with no binary.
  - Test with synthetic fixtures only: invented names, coordinates, phone numbers and identifiers. **Do not open or view any challenge image or preview, and do not send any image to Gemini or any other model API to find regions.**
  - Write all redaction and detection tests (SPEC §18.2), including the zero-API-call fail-closed tests and the OCR-unavailable case.
  - **HARD STOP:** ask Ali to run `--detect` on the 15 images, review each masked preview locally (`--preview --grid`), correct missed or excess regions and approve each image (`--approve`). Give him the per-image checklist from SPEC §8.3. Do not continue to any API call until he confirms.
- **Stage 1b (proof of concept).**
  - **HARD STOP before the first API call:** confirm with Ali that (1) he has read the current Gemini API terms (record the date for the README), (2) `GEMINI_API_KEY` is set in `source/.env`, and (3) the free-tier rate limits for the candidate models are known.
  - Then verify the real SDK: the installed `google-genai` version, `response_json_schema` support, model IDs from `client.models.list()`, and whether responses expose usage metadata and a model version (P11).
  - Run the proof of concept per SPEC §9.10 on masked KESC_0004 only, through `interaction_log.py` with `kind: "poc"` and `--stage 1b`.
  - Record actual results and `record_id`s in `eval/poc.md`.
  - If no candidate passes strict validation, stop and report with evidence. Don't loosen validation to make it pass.
- **Stage 3 (ground truth).** Provide the empty training ground-truth templates and validation. **Ali drafts the 5 files by hand from the local images; do not view the images.** **HARD STOP:** Ali verifies every file before evaluation uses it.
- **Stage 4 (extractor).**
  - Write `prompts/extraction.md` and `prompts/schema_repair.md` as v1, with changelog rows.
  - Implement retries and schema repair so every attempt is logged. Provider re-extraction is added with the provider rule in stage 6.
  - Implement `export_trajectory.py api`.
- **Stage 5 (evaluation).**
  - Run evaluation with `--stage 5`.
  - Each prompt iteration is a version bump with a changelog row.
  - Report the metrics exactly as SPEC §18.4 defines them, with run IDs.
  - Pin the model in `.env.example` and the README only after the evaluation.
  - Tag `prompt-v1` when the prompt is frozen. From then on, do not change the extraction prompt because of test-bill results; fix code defects only, recording each in the commit message and stage report (SPEC §18.3, decision 24).
- **Stage 8 (batch).**
  - **HARD STOP before the final test-set run:** confirm all 10 test images have reviewed entries, and that A3 is decided or recorded as unset. Don't change any prompt after this run; fix code defects only.
  - Generate the CSVs only with `run_batch.py`.
  - Report verification results, the exit code and the `run_id` honestly. Exit-code-2 items must be listed for Ali.
- **Stage 9a (UI foundation).**
  - Extract the brand tokens from the live site (SPEC §15.1):
    - download the homepage and its stylesheets with `curl` into a temporary directory **outside** the repository;
    - extract colors, font families and CSS variables;
    - map them to the header/navigation, primary buttons, links, headings, body text, footer and accent icons;
    - record each token in `source/eval/ui/brand-reference.md` with its value, source URL, selector and date.
    If network access fails or a value is ambiguous, ask Ali to read the computed styles in browser DevTools for the named elements. Don't commit downloaded site files.
  - Check the font licence. Use the site's fonts only if freely licensed for this use; otherwise pick and document an equivalent open font.
  - Build `theme.py`, `.streamlit/config.toml`, `assets/styles.css` (the single stylesheet, using CSS variables; Streamlit-internal overrides in one commented `data-testid` block), `components.py` (typed; escapes all dynamic text) and the app shell and navigation (SPEC §15.3).
  - Write the component, escaping and contrast tests (SPEC §18.5).
  - **HARD STOP:** if any brand value is still `UNVERIFIED`, ask Ali before using it.
- **Stage 9b (screens and states).**
  - Implement all six screens in SPEC §15.4 and every state in §15.5, composed only from shared components. There are four sidebar destinations; progress and overview are Dashboard states (SPEC §15.3). The upload card, review step, blocked state and README state the best-effort detection limitation (SPEC §8.7, §15.6). Implement the redaction review and approval step (SPEC §15.4, §15.5).
  - Write `prompts/freeform.md` v1 and implement `answer_freeform` through `interaction_log.py`.
  - Use Altair for the consumption chart, styled from the tokens.
  - Add `streamlit.testing.v1.AppTest` smoke tests with the pipeline mocked.
  - Run the app and take the minimum screenshot set in SPEC §15.9.3, using masked images only. Save them to `source/eval/ui/screenshots/`. Screenshots that contain a bill image are for Ali to inspect; don't view them yourself.
  - Do the keyboard walkthrough and contrast verification.
  - Report each §15.9 criterion as met or not met, with evidence. Don't mark the stage complete while any criterion is unmet.
- **Stage 10** is optional. Do it only if time allows, and only after `prompt-v1`.
- **Stage 11.**
  - Run `export_trajectory.py api --all`.
  - Make sure the design export (from Ali), all stage prompts and all sanitized sessions are in place.
  - Complete `trajectory/README.md` and `INDEX.md`, including gap entries for anything not captured.
  - Present everything for Ali's review. **HARD STOP:** don't commit any trajectory file until Ali marks it `reviewed`. `export_trajectory.py check --strict` must pass on the final tree.
  - Complete the README per SPEC §19, including the AI-interaction-records section.
  - Run a clean-clone check: clone to a temporary folder, create a fresh venv, install, run the tests and start the app. Report the result.
  - **Public GitHub setup and push:** prepare the remote setup and the exact commands (SPEC §2.5). Before any push, list `git ls-files` and confirm no private path is tracked. **HARD STOP:** run nothing against a remote, and don't make the repository public, until Ali approves the exact remote and visibility. Push only on his explicit go-ahead.

## 6. Quality bar

- Correctness first; then traceability and reproducibility.
- When time is short, the order is: extraction, validation, both CSV exports, tests, the README and a functional, polished UI. Cut first: optional evaluation runs (stage 10, N = 3, extra prompt iterations), then extensive screenshot testing, then demo polish (SPEC §20).
- Deterministic business logic: no model calls in Level 1 projection, checks, normalization or Q1–Q12.
- Exact numbers: use `Decimal` for all amounts, never floats. The JSON writer follows SPEC §11.1.
- Every failure path gives a clear typed error and a useful message. No bare `except`. No swallowed exceptions. Interaction records are written even on failure paths.
- No secrets, images or raw responses in anything that could be committed. All runtime model logging goes through `interaction_log.py`.
- Small, readable modules and functions, each with a docstring stating its responsibility. Comments explain *why*, not *what*.
- The UI and batch both go through `pipeline.process_bill`.
- The UI must look like a professionally designed 10Pearls product: an elegant, restrained enterprise SaaS dashboard with deep navy, white, refined neutrals and a sparingly used brand accent; generous spacing, clear hierarchy, subtle borders and shadows; consistent reusable components; responsive and accessible (WCAG 2.1 AA). It must not be default Streamlit, a generic hackathon dashboard, or a copy of the corporate website. Polish never comes before correct numbers. UI values must match the CSV outputs exactly.
- Every result is traceable: CSV runs, evaluation reports and UI sessions link to `run_id`, `bill_request_id`, prompt versions and the Git commit.
- Keep `SPEC.md`, the README and the code consistent. If implementation reveals that the spec is wrong or impossible (e.g. the Gemini schema is rejected), stop and propose a specific change to Ali instead of silently diverging.

## 7. Communication

- Be concise. After each stage, report results as described in §5.
- Don't ask permission for routine choices.
- Do ask before:
  - spec changes;
  - privacy-gate matters;
  - deviating from pending-decision defaults;
  - destructive actions;
  - using any brand value you couldn't verify from the live site;
  - using 10Pearls logos or trademarked assets (O8);
  - committing any trajectory record;
  - pushing to any remote or making the repository public;
  - each hard stop listed above.
- If you're blocked, say exactly what is blocking you and what you need from Ali.

Begin with Step 0.
