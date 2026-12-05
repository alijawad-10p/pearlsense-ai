# Outcome: stage 05, first Gemini proof-of-concept preparation (agent-written summary)

- Tool: Claude Code (VS Code extension)
- Source: written by the coding agent after the work; it is a summary, not a verbatim record. The instructions are in `prompt.md`.
- Review status: not yet reviewed
- Stage numbering: "Stage 05" follows the user's labels. **No Gemini generation request was made**, no image or preview was opened, and the redaction registry and approvals were not touched.

## Work done

1. **Model configuration.** `MODEL_NAME` in `source/.env` was set to `gemini-3.8-flash` with an in-place single-line edit, without printing or reading the file's contents. The other four lines are preserved (line count checked). The ID is one of those returned by `models.list()`; it has not been used for a request.
2. **`prompts/extraction.md` (`extraction-v1`).** The first real extraction prompt, frozen before any request. It requires transcription of printed values only, exact printed signs and decimals, amounts as digit strings, null for missing or doubtful values, no inference or arithmetic, black rectangles treated as not printed, handwriting, stamps and overlays ignored, and no personal identifiers. Because the schema has no confidence field, "distinguish uncertain from confident" is expressed as: give a value only if every character is clear, otherwise null; history payment cells use `unreadable`; difficulty is flagged through the `notes` codes. It also gives field, charge-type, tax-type and layout guidance taken from SPEC §2, §4.1 and §7.1. Examples in it are invented, and it holds no bill-specific values.
3. **Versioning.** An `extraction-v1` row with the SHA-256 and rationale was added to `prompts/CHANGELOG.md`; the existing hash test enforces the freeze. The `prompt-v1` Git tag is not created (nothing is committed yet).
4. **Tests.** `tests/test_extraction_prompt.py`: header and hash, required rules, every top-level and `printed_totals` key and every enum value of the schema named in the prompt, no arithmetic instructions, no bill identifiers or known bill values, other prompts still placeholders.
5. **Docs.** `eval/poc.md` (prompt section and model status), README status line, SPEC change-log row.

## Follow-up correction (before the first request)

- **Core Rule 5 aligned with decision A7.** The first draft said to ignore all handwriting and to record it only through `notes`, which conflicted with A7. The corrected rule keeps handwritten numbers that clearly represent bill information (read exactly as written, under the confidence rule, with the note `handwriting_present`), ignores identifying handwriting and non-bill annotations, and keeps ignoring PAID and bank stamps, circles, ticks, photo overlays and watermarks unless one clearly marks or changes a printed bill value. A circle or tick around a printed value does not change it. If handwriting or a stamp covers a value so it cannot be read with confidence, the value is null with the note `stamp_overlaps_values`. Only that one line of the prompt changed.
- **Versioning.** The new file hash is recorded on the `extraction-v1` changelog row. The earlier pre-request draft hash is kept as the `extraction-v1-draft` row, marked superseded and never used for any request. The version label `extraction-v1` has still never been used for a request.
- **Tests and docs.** `tests/test_extraction_prompt.py` now checks the A7 wording of Rule 5, the superseded draft row and the section structure. `eval/poc.md`, the README registry sentence and SPEC §9.2 item 4 (plus a change-log row) were updated.
- **Stale registry statements corrected** in `eval/poc.md` and the README. The Stage 04 records are reviewed historical records and were left unchanged; their registry wording is superseded by this summary.

## Second follow-up (final wording of Core Rule 5)

- The Rule 5 wording described above was adjusted once more before any request. Final rule: a clearly readable handwritten number that represents bill information is kept (note `handwriting_present`); handwriting that obscures a printed value gives null with `handwriting_present`; a stamp that obscures one gives null with `stamp_overlaps_values`; identifying handwriting and non-bill annotations are ignored; a circle or tick around a printed value does not change it; PAID and bank stamps, photo overlays and watermarks are never a source of bill values. Only that line of the prompt changed. This supersedes the Rule 5 wording in the previous section.
- The changelog now holds the live `extraction-v1` row plus two superseded, never-used drafts (`extraction-v1-draft` and `extraction-v1-draft-2`). The final prompt SHA-256 begins `8fcefb3edacd`. The tests, `eval/poc.md` and SPEC §9.2 item 4 were updated to match.
- `data/redaction.json` was not changed by this work and is not part of the prompt changes.

## Decisions and limitations

- No schema change: a per-field confidence field was considered and not added, as it would redesign the contract.
- The prompt was written from the SPEC and the organizers' guide rules only and was not tuned on any bill, preview or result. Whether it works is unproven.
- `gemini-3.8-flash` is only known to be listed. Free-tier availability, limits (still unverified, for Ali to record from AI Studio) and server-side acceptance of the schema's size are unproven until the first request.
- Registry state, checked by reading the validated entries (hashes and counts only): the committed `data/redaction.json` is `{}`; the uncommitted working copy has entries for the five training bills, with `KESC_0004` approved by Ali on 2026-12-05 and the other four unreviewed. An earlier version of this summary wrongly said the gate blocks every image; that was stale. The `RedactedImage` path for `KESC_0004` has not been run on the real image, and no script yet chains load, `redact()` and `generate()`.
- The first request is on hold for Ali's review.

## Results

See the final report in the session. The five checks and `git diff --check` were run from `source/` after these records were added.
