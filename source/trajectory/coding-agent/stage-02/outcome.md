# Outcome: stage 2, extraction contract (agent-written summary)

- Tool: Claude Code (VS Code extension)
- Source: written by the coding agent after the work; it is a summary, not a verbatim record. The instructions are in `prompt.md`.
- Review status: not yet reviewed
- Stage numbering: the user called this "Stage 1". The work matches SPEC §20 stage 2 plus the `normalize.py` and `checks.py` parts of stage 6, so it is filed under `stage-02`. SPEC stage 1a and 1b (redaction, proof of concept) have not started.

## Work done

1. **O2 (SPEC §21.3).** Closed as a working assumption, labelled unconfirmed by the organizers: each Level 1 field is scored on its own by exact match (§18.4), with the approved A1 and A2 defaults. The follow-up instruction then removed every "ask the organizers" condition from the §19 checklist, the stage 8 gate (SPEC and IMPLEMENTATION_PROMPT) and the A1 and §21.2 wording. No gate now waits on an organizer answer. The README states the rule as an unconfirmed assumption.
2. **`source/schemas.py`.** Strict Pydantic v2 models from SPEC §7.1: `ExtractedBill` (Level 1 fields plus the internal Level 2 fields), `Level1Bill` (18 keys in the organizers' order, `to_dict()`), `NormalizedBill` and `MonthUsage`. Every key is required, unknown keys are rejected, amounts must be plain digit strings that become `Decimal`, dates must be real ISO dates, list caps and the `payment_cell`/`payment` rule are enforced.
3. **`source/normalize.py`.** Month-label parsing, `YYYY-MM` keys, the 12-month window, the KE year walk, the KE payment-table join, register classification, late-tier ordering. Discrepancies become flags and the row is kept out of `months`; no printed value is changed.
4. **`source/level1.py`.** `project()`, `failed_bill()` and the exact JSON writer (SPEC §11.1). A1 is isolated in `_map_disco_new_template` and A2 in `_readings`, both marked `# DECISION`.
5. **`source/checks.py`.** All 18 checks (C1 to C8, N1 to N3, L1, L2, K1 to K5). Each returns pass, flag or n/a with the compared numbers, and layout checks are n/a elsewhere. Checks never modify the bill.
6. **Tests.** `tests/factories.py` (synthetic builders), `test_schemas.py`, `test_level1.py`, `test_normalize.py`, `test_checks.py`. They use invented values and the hand-verified numbers printed in SPEC §13.3.
7. **Follow-up corrections.**
   - SPEC §21.6 (new) records implementation decisions I1 (subsidy sign), I2 (N3 credits and adjustments) and I3 (L1 reconciliation), each with known limitations. The code cites these IDs.
   - Three tests lock the documented behaviour.
   - README points to §21.6.
   - SPEC change log has a row for the O2 closure and §21.6.

## Decisions

- **I1:** the A1 subsidy line is always `-abs(Subsidies)`; N1 compares against the magnitude. Limit: a wrong printed sign cannot be detected.
- **I2:** N3 sums Current Bill, Arrears, Installment, Adjustments, W.E credit, Lock-open credit and Total FPA as printed, blank as 0. Limit: the credit sign convention is unverified, so a consistent bill may flag.
- **I3:** L1 reports two independent comparisons. Limit: rule (b), Current Bill + Total FPA = Payable within, was taken literally from §13.3 and may flag a consistent bill if Current Bill already includes FPA. A test shows rule (a) passing while (b) flags.
- A non-KE bill is the new template when it prints Total Electricity Charges; the old LESCO layout is detected by the printed LESCO and Govt totals.
- A1 `total_taxes` falls back to the combined tax amount when no total is printed.

## Deviations from the spec or the instruction

- **Stage label:** filed under `stage-02`, not `stage-01` (see above).
- **Gemini response schema (§7.2) not built.** The instruction did not list it. `gemini_response_schema()` and its keyword test are still due in stage 2 as SPEC §20 defines it.
- **Not built (out of scope):** the provider rule (§13.2), calculations, answers, Level 2 text, extractor, redaction, UI.
- **`pyproject.toml`:** added a ruff `PT018` ignore for `tests/*`, so tests may combine assertions.
- **`IMPLEMENTATION_PROMPT.md` edited** (section 4 and the stage 8 hard stop) to remove the O2 gate, as instructed. No file in `source/prompts/` was touched.
- **Unverified rules:** the I2 and I3 conventions could not be checked against bills, because no agent may open challenge images. Ali can check them against his reviewed ground truth.
- **Test slips fixed along the way:** a wrong expectation about a nullable date, an exponent check that matched the letter in `KE`, a test bill missing a field that made a check n/a, and a failed first `sed` edit that I redid in Python. None changed the code under test, apart from lint and type fixes.

## Results

Final run after the follow-up corrections (all from the `source` folder):

- `python -m pytest`: 303 passed (116 before this stage).
- `python -m ruff check .`: all checks passed.
- `python -m ruff format --check .`: 43 files already formatted (the count includes the Markdown records).
- `python -m mypy .`: no issues in 18 source files.
- `python export_trajectory.py check`: 0 errors, 2 warnings, exit 0 (the two stage-02 records are pending review). `check --strict` fails with those same 2 pending records, as designed.
- No challenge image was opened, no model API was called, and nothing was staged, committed or pushed.

## Files

- **Modified:** `SPEC.md`, `IMPLEMENTATION_PROMPT.md`, `source/README.md`, `source/pyproject.toml`, `source/trajectory/INDEX.md`.
- **New code:** `source/schemas.py`, `normalize.py`, `level1.py`, `checks.py`.
- **New tests:** `source/tests/factories.py`, `test_schemas.py`, `test_level1.py`, `test_normalize.py`, `test_checks.py`.
- **New records:** `source/trajectory/coding-agent/stage-02/prompt.md` and `outcome.md`, both `sanitized-pending-review`.
- **Not exported:** the stage 2 session transcript.
