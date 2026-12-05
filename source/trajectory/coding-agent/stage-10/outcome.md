# Outcome: stage 10, K3 floor-at-zero fix (agent-written summary)

- Tool: Claude Code (VS Code extension)
- Source: written by the coding agent after the work; it is a summary, not a verbatim record. The instructions are in `prompt.md`.
- Review status: not yet reviewed
- Stage numbering: "Stage 10" follows the user's labels. **No Gemini request was made for this stage**, no challenge image or preview was opened, `.env` was not read, the `extraction-v1` prompt, the compact provider schema and the extraction code were not changed, and `source/data/redaction.json` was not modified by this stage.

## Why

The training-bill extraction run (five approved training bills, one request each, no failures) flagged check K3 on KESC_0004. A follow-up review of that bill's existing structured extraction and of `checks.py` found:

- K3 computed `current_bill + previous_dues` and required it to equal `payable_within_due_date` within PKR 1. The inputs were present, with the printed previous dues used (not the arrears fallback).
- On this net-metering bill the previous dues are a credit that is larger than the current charges, so the sum is negative, while the extracted payable within the due date is zero (and so is the payable after it, and the late-tier surcharges all read zero or null).
- The other checks on the bill pass, including K2 (charges plus taxes equal the current bill; opening balance plus payments equal previous dues). Nothing in the structured data pointed to an extraction fault.
- The old K3 rule had no floor: it demanded a negative payable, which a bill cannot print when a credit covers the charges. The review therefore classed the flag as a limitation of the check logic, not as an extraction fault.

## Work done

1. **`checks.py` (`_k3`).** The balance is `current_bill + previous_dues` (arrears when previous dues are not printed, as before). If the balance is zero or negative, K3 passes when the printed payable within the due date is zero within the PKR 1 tolerance, and flags otherwise (including a negative printed payable). If the balance is positive, K3 is unchanged: the balance must equal the payable within PKR 1. K3 is still skipped when any of the three values is missing.
2. **SPEC §13.3.** The K3 row states the rule, and one change-log row records it.
3. **No other behaviour changed.** Extraction, prompts, the schema and every other check are untouched.

## Changed files

- `source/checks.py`
- `source/tests/test_checks.py`
- `SPEC.md`
- new: `source/trajectory/coding-agent/stage-10/prompt.md` and `outcome.md`, and two rows in `source/trajectory/INDEX.md`

## Tests and checks

Three new synthetic regression tests in `tests/test_checks.py`, with invented values only:

1. **Credit exceeding charges.** A zero payable passes, and so does one under PKR 1; a payable of 1,000 flags, and so does a negative payable.
2. **Exact zero balance.** A zero payable passes, and a non-zero payable flags.
3. **Positive balance.** An exact sum and a sum within PKR 1 pass; a difference of PKR 2 flags; a zero payable flags.

Results: pytest 805 passed (802 before); Ruff check and format clean; mypy strict clean on 46 source files; `git diff --check` clean. The strict trajectory check reports only the two new rows as not yet reviewed (see the validation note in the session).

**KESC_0004 recheck.** The checks were re-run locally on the existing structured extraction record from the local interaction log, with no new request. Result: no check flags; K3 now passes.

## Limits

- **The printed zero payable has not been visually verified.** The conclusion that the zero payable within the due date is a genuine printed value is an inference from the structured result (the payable after the due date and the late-tier surcharges also read zero). No one has compared it with the KESC_0004 image. Ali still needs to confirm, on the local image, that the payable line prints as zero and that the previous dues line shows a credit.
- The rule is a floor at zero for every KE bill, not only net-metering ones. It cannot catch a wrongly extracted zero payable when the true balance is a credit, which K3 can no longer distinguish from a correct zero.
- Only the KESC_0004 case motivated the change; no other bill with a credit balance was available to test against.
- The recheck covers one extraction run of one bill. It is not a ground-truth verification.

---

## Correction addendum, 2026-12-05

*Added after the user's review of the first K3 change and the follow-up instruction recorded in `prompt.md`. The sections above are the original outcome, kept unchanged as historical context. Where they differ from this addendum, **this addendum is current**. This addendum is agent-written and has not been reviewed.*

### Why the zero-only behaviour was corrected

The first change accepted only a printed payable of zero when `current_bill + previous_dues` was zero or negative, and flagged every other payable, including a negative one. A review against the previous behaviour found that this was stricter than requested: before the change, a payable equal to the negative sum passed, and nothing showed that a real KE bill cannot print a credit as a negative amount due. The change would therefore have flagged such a bill that had passed before. This also makes the original outcome's statement that a bill "cannot print" a negative payable under a credit (Why, last bullet) and its statements that K3 "flags otherwise (including a negative printed payable)" (Work done, item 1) and that a negative payable flags (Tests, item 1) no longer correct.

### Final rule

Let the balance be `current_bill + previous_dues` (the arrears when previous dues are not printed, as before).

- **Balance zero or negative:** K3 passes if the printed payable within the due date is zero within PKR 1, or equals the balance within PKR 1. Any other payable flags.
- **Balance positive:** unchanged. The balance must equal the payable within PKR 1.
- K3 is still not applicable when the current bill, the dues or the payable is missing.

The SPEC §13.3 K3 row and its change-log row were reworded to this rule. `checks.py` changed only in `_k3`; no other check was touched.

### Additional regression coverage

The three original K3 tests were replaced by six, all with invented values:

1. Credit exceeding the charges: zero passes, the literal negative balance passes, a positive payable flags, and a different negative payable flags.
2. Credit rejection boundaries: within PKR 1 of zero passes and PKR 1.01 flags; within PKR 1 of the balance passes and PKR 1.01 away flags.
3. Exactly zero balance: zero and PKR 1.00 pass; PKR 1.01 and a larger payable flag.
4. Positive balance, unchanged: an exact sum and a sum within PKR 1 pass; a difference of PKR 2, a zero payable and a negative payable flag.
5. The arrears fallback with a credit and no printed previous dues: zero and the balance pass; a positive payable and a different negative payable flag.
6. A missing payable, current bill or dues under a credit stays not applicable.

### Final validation results

- pytest: 815 passed for the whole suite (this includes the quota-logging tests added in the same working tree, which are outside this stage).
- Ruff check clean; Ruff format check clean (90 files); mypy strict clean on 46 source files.
- Strict trajectory check: 0 errors before this addendum and the INDEX status change; the two Stage 10 rows are now marked for re-review, so the strict check reports them again until the user reviews them.
- `git diff --check` clean.

### KESC_0004 still passes K3

The checks were re-run locally on the existing structured extraction record for KESC_0004 from the local interaction log, with no new request. K3 still passes, and no check flags.

### Limits that still apply

- The printed zero payable on KESC_0004 has still not been visually verified by anyone; the zero payable is an inference from the structured result.
- The rule applies to every KE bill with a credit balance, not only net-metering ones. It will accept a wrongly extracted zero payable under a credit, which it cannot tell apart from a correct zero.
- The recheck covers one extraction run of one bill. It is not a ground-truth verification.
