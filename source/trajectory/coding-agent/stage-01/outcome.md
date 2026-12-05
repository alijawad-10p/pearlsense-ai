# Outcome: stage 1a, redaction gate (agent-written summary)

- Tool: Claude Code (VS Code extension)
- Source: written by the coding agent after the work; it is a summary, not a verbatim record. The instruction is in `prompt.md`.
- Review status: not yet reviewed
- Scope: the minimal redaction gate only (SPEC §3, §8.1, §8.3). SPEC §20 stage 1a also lists a command line and skeleton entries for all 15 images; those are not built, see Deviations.

## Work done

1. **`source/redaction.py`** (new).
   - **Registry models** (strict Pydantic, unknown keys rejected): `Region` (a box and one of the ten reasons), `Entry` (hash, dimensions, review fields, `regions`, `exceptions`) and `RedactionConfig` (`bill_id` to `Entry`).
   - **Approval validation:**
     - A reviewed entry needs `reviewed_by == "Ali"` and a real `reviewed_on` date that is not in the future.
     - An unreviewed entry must not carry approval details.
     - `reviewed` must be a real boolean.
   - **Box validation:** boxes are integers (floats, strings and booleans are refused), not negative, non-empty and not inverted, and inside the entry's own width and height. `exceptions` are validated the same way and never applied.
   - **Registry rules:** `bill_id` keys are restricted to letters, digits, `_` and `-`; two entries cannot share one original hash; one bad entry makes the whole file invalid.
   - **`load_config` and `parse_config`:** a missing, unreadable or malformed file raises `RedactionError`.
   - **`RedactionConfig.find`:** looks up by `bill_id`, then by hash. A known name whose hash differs fails, and never falls back to another entry.
   - **`redact(original, sha, bill_id, config)`:** requires a reviewed entry, a matching hash and matching dimensions, and every box inside the image. It paints each box black on an RGB copy and verifies with `getextrema()` that every masked pixel is `(0, 0, 0)`. The original is never changed. It returns a `RedactedImage` with the masked pixel hash, entry hash, mask count and resolved `bill_id`.
   - **`RedactedImage`:** a frozen dataclass whose constructor needs a private module token, so only this module can build one. `require_redacted()` is the guard the future extractor must call; bytes, paths and plain Pillow images raise `TypeError`.
   - **`write_preview`:** writes a masked PNG into `source/.masked/` (or a given folder) under a restricted file name, so it cannot escape the folder. It accepts only a `RedactedImage`.
2. **`source/config.py`:** added `REDACTION_CONFIG_PATH` and `MASKED_DIR` constants.
3. **`source/data/redaction.json`:** created as `{}`. It is valid and means every image is blocked until Ali adds reviewed entries.
4. **`source/tests/test_redaction.py`** (85 tests, synthetic in-memory images only).
   - **Approved:** correct masking, nothing changed outside the boxes, original untouched, half-open box edges, an empty reviewed entry giving 0 masks, exceptions not applied, any input mode becoming RGB, lookup by hash.
   - **Pending:** a pending entry loads but never redacts, and counts report reviewed and pending.
   - **Missing:** no entry, an empty registry, a missing or unreadable file.
   - **Mismatch:** hash, dimensions, bad hash format, non-image input.
   - **Invalid:** fifteen bad region shapes (applied to both regions and exceptions), incomplete or non-Ali approvals, bad entry fields, missing keys, duplicate hashes, restricted `bill_id` names, malformed JSON, and a failed pixel check.
   - **Gate integrity:** `RedactedImage` cannot be built directly or with a forged token, `require_redacted` accepts only the real class, no other module constructs it, previews cannot escape their folder, and the committed registry is valid.
5. **`source/README.md`:** the redaction-workflow section now describes the implemented gate and what is still to be completed.

## Decisions

- **Box convention:** half-open `[x0, y0, x1, y1)`, drawn with `x1 - 1` and `y1 - 1` in Pillow and verified with `crop((x0, y0, x1, y1))`. SPEC §8.1 does not say whether `x1` is inclusive; this is recorded in the module docstring and the README.
- **Approver:** `reviewed_by` must equal `"Ali"`. This only keeps an agent-written entry from passing by accident. It is not security, because anyone who can edit the file can type the name.
- **Future dates:** `reviewed_on` after today is rejected.
- **Masked hash:** `masked_sha256` hashes the masked RGB pixels with mode and size. SPEC §9.7 also describes a hash of the final encoded bytes; that belongs to `imaging.py` in stage 4.
- **EXIF:** `redact` expects the image already oriented, as SPEC §8.1 defines. Orientation handling belongs to `imaging.py`.
- **Registry state:** `redaction.json` is `{}`. Nothing is pre-approved.

## Deviations from the spec or the instruction

- **Not built, by instruction or scope:**
  - the `--init`, `--preview` and `--grid` command line (SPEC §8.3);
  - skeleton entries for the 15 challenge images (they need the images, which no agent may open);
  - `imaging.py` and `extractor.py`;
  - Gemini calls;
  - the UI;
  - the stage 1a hard stop with Ali's per-image review checklist.
- **Zero-API-call tests:** SPEC §18.2 asks for fail-closed tests that assert zero Gemini calls with a mocked client. No client or extractor exists yet, so the tests assert `RedactionError` and the absence of a `RedactedImage`, which is the only thing `require_redacted` lets through. The mocked-client assertions are due with `extractor.extract()` in stage 4.
- **Unreviewed guarantee:** the code cannot stop someone from hand-editing `redaction.json` to say `reviewed: true`. That is the review step itself, which belongs to Ali.
- Extraction prompts in `source/prompts/` were not modified.

## Results

All commands from the `source` folder:

- `python -m pytest`: 388 passed (303 before this stage; 85 are new).
- `python -m ruff check .`: all checks passed.
- `python -m ruff format --check .`: 47 files already formatted (the count includes the Markdown records).
- `python -m mypy .`: no issues in 20 source files.
- `python export_trajectory.py check`: 0 errors, 4 warnings, exit 0 (the four stage-01 and stage-02 records are pending review). `check --strict` fails on those same four, as designed.
- No challenge image or the challenge folder was opened or listed, no mask was created, no model API was called, and nothing was staged, committed or pushed.

## Files

- **New:** `source/redaction.py`, `source/data/redaction.json`, `source/tests/test_redaction.py`, `source/trajectory/coding-agent/stage-01/prompt.md`, `outcome.md`.
- **Modified:** `source/config.py`, `source/README.md`, `source/trajectory/INDEX.md`.
- **Not exported:** the stage 1a session transcript.
