# Coding-agent prompt: stage 10, K3 floor-at-zero fix

- Tool: Claude Code (VS Code extension)
- Source: user messages in the current Claude Code session, copied from the session transcript
- Received: 2026-12-05
- Stage numbering: "Stage 10" follows the user's stage labels (Stage 09 was the Stage 08 audit fixes). The work changes the KE arithmetic check K3 after the training-bill extraction run flagged it on KESC_0004. A separate earlier user request investigated the flag; it is not part of this record. No Gemini request was made for this stage, no challenge image or preview was opened, and the redaction registry was not touched.
- Review status: not yet reviewed
- Each prompt is between its `~~~~` fences, unmodified, in the order received. The first fence is the initial prompt, the second is a follow-up instruction.

~~~~text
Implement the K3 floor-at-zero fix.

- When `current_bill + previous_dues` is zero or negative, accept a printed payable of zero.
- For positive balances, retain the existing ±1 tolerance.
- Add synthetic regression tests for credit exceeding charges, exact zero, and a positive balance.
- Update SPEC §13.3 with the rule.

Keep extraction and prompts unchanged. Run the full test suite, lint, format check and mypy. Report changed files and results. Do not inspect images, make Gemini requests, or stage/commit.
~~~~

## Follow-up instruction 1, received 2026-12-05

Sent after the user's review of the first K3 change; it corrects the zero-only behaviour.

~~~~text
Make the targeted K3 correction identified in your review.

When the calculated balance is zero or negative, accept either a printed payable of zero or a printed payable matching the calculated balance, using the existing ±1 tolerance for both. Keep the positive-balance behavior unchanged.

Add focused regression tests covering both accepted cases, rejection boundaries, and the arrears fallback with a credit balance. Update the corresponding SPEC rule and change-log wording to match.

Do not change unrelated checks or refactor the implementation.

Run the relevant tests and full validation suite, including Ruff, formatting and strict mypy.

Do not stage or commit. Do not inspect images, read `.env`, or make Gemini requests.

Report the exact files changed, validation results and any remaining concerns.
~~~~
