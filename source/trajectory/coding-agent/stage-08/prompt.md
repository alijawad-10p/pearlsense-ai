# Coding-agent prompt: stage 08, batch runner and CSV exports

- Tool: Claude Code (VS Code extension)
- Source: user message in the current Claude Code session, copied from the session transcript
- Received: 2026-12-05
- Stage numbering: "Stage 08" follows the user's stage labels (Stage 07 was the production extraction pipeline). The work implements the batch runner, the deterministic Level 2 answers and the CSV exports (SPEC §12, §14). No Gemini request was made, no challenge image or preview was opened, `.env` was not read and the redaction registry was not touched.
- Review status: not yet reviewed
- The prompt text is between the `~~~~` fences below, unmodified.

~~~~text
Continue from commit `5ae12ff`.

Implement the batch runner and mandatory CSV exports using the existing pipeline and SPEC.

Scope:
- Add `run_batch.py` to process the supplied test folder through `process_folder()`.
- Generate `output/level1.csv` with exactly the required `bill_id,json` columns.
- Generate `output/level2.csv` with the required `bill_id,question_id,question,answer` columns and all 12 questions per bill.
- Preserve official schema, question wording, ordering, UTF-8 and correct CSV quoting.
- Use null/unavailable handling exactly as defined in SPEC. Never invent missing values.
- Ensure failed bills are represented consistently and do not stop processing other bills.
- Keep calculations and Level 2 answers deterministic. Reuse shared validated extraction data.
- Add clear CLI exit codes and a concise run report.
- Add synthetic tests for row counts, ordering, quoting, nulls, failures and output validation.

Keep the design simple. Do not add frameworks or duplicate extraction logic.

Do not access challenge images or `.env`, make Gemini requests, or modify `source/data/redaction.json`. Use synthetic fixtures and mocked responses only. Do not change the frozen extraction prompt or provider schema.

Run pytest, Ruff check/format, mypy, strict trajectory validation and `git diff --check`. Update SPEC and add the next trajectory stage with this prompt verbatim. Leave it pending review.

Report deliverables, checks and blockers only. Do not stage, commit, tag or push.
~~~~
