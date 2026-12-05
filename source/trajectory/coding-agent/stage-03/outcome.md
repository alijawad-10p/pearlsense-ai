# Outcome: stage 03, automatic redaction (agent-written summary)

- Tool: Claude Code (VS Code extension)
- Source: written by the coding agent after the work; it is a summary, not a verbatim record. The instructions are in `prompt.md`.
- Review status: not yet reviewed
- Stage numbering: "Stage 03" is the user's label for the SPEC §20 stage 1a detection work.

## Work done

1. **Decisions.** SPEC §21.2 R1 to R7 are marked approved on 2026-12-05 with their defaults, with a change-log row. §8 and the stage 1a row now say detection is built.
2. **`pii_detect.py`.** Local detection: Tesseract through `pytesseract` (lazy import, English only, 60 second timeout) returns words with pixel boxes. Rules work on those coordinates: labelled meter, consumer, reference and account identifiers, labelled person, reader and address values, GPS (pairs, hemisphere, degrees-minutes, labelled), mobile and landline numbers, national IDs, emails and long digit runs. Preserve rules keep amounts, dates, months, tariffs and quantities unmasked, and billing lines suppress the loose rules. Candidates carry a box, a reason and a rule name, never text. Boxes are padded 4 px, clipped and de-duplicated.
3. **`imaging.py`.** Read-only image loading (PNG and JPEG, EXIF orientation, SHA-256 of the file bytes) with `ImageError` for bad files.
4. **`redaction.py`.** Added proposals (`propose`, union with earlier regions, idempotent, never touches approved entries), `correct` (add or remove, withdraws approval), `PreviewImage` (not a `RedactedImage`, rejected by `require_redacted`), `approve` (needs the preview of exactly those regions), `approve_session` (never persistable), the region-set hash recorded at approval and re-checked on load (R7), atomic `save_config`, and the CLI `--init`, `--detect`, `--preview [--grid]`, `--approve`. Approval needs the owner to type the bill id and there is no `--yes`.
5. **Dependencies.** `pytesseract==0.3.13` pinned; mypy override for it.
6. **Tests.** `test_pii_detect.py`, `test_redaction_workflow.py`, `test_imaging.py`, and a changed `entry()` helper in `test_redaction.py`. All use synthetic images, invented values and mocked OCR. One test uses the real binary and is skipped when it is absent. After Tesseract was installed, that synthetic real-Tesseract smoke test passed in 23 seconds and the full test suite passed with zero skips.
7. **Docs.** SPEC, IMPLEMENTATION_PROMPT and `source/README.md` updated. Stage 00, 01 and 02 records are unchanged.

## Decisions and deviations

- The existing fail-closed gate is unchanged. Proposals and previews are never sendable; only an approved entry with a matching region hash yields a `RedactedImage`.
- The prompt asked for "regex and label-based name detection". Names are detected only after a label (such as "Consumer Name:"); unlabelled names are not detected.
- The registry schema gained `reviewed_regions_sha256`, so approved entries written before this change would need it. The committed registry is empty, so none are affected.

## Limitations

- **Tesseract verified, but not on real bills.** Tesseract 5.5.5 (leptonica 1.87.0, English and OSD data only) was installed with `brew install tesseract` after the implementation was written. Only synthetic images were run through it. **OCR detection on the actual challenge bills has not been run or validated**; detection quality on real bills is unknown. Ali must run `--detect` and review every preview.
- Detection is best-effort. It misses handwriting, stamps, Urdu text, text in photos and unlabelled names, and a value on the line after its label. Rules can also mask billing data, so previews must be checked for both.
- No automatic meter-photo segmentation (R4); the reviewer adds a box.

## Results

See the final report in the session. The five checks were run from `source/` after the records were added.
