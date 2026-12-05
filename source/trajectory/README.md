# AI interaction records

This folder holds the sanitized, human-reviewed record of AI-assisted development for PearlSense AI (SPEC §16). Raw logs and transcripts never come here; they stay in `source/logs/`, which Git ignores.

## Layout

| Path | Contents |
|---|---|
| `INDEX.md` | One row per record: id, date, type, stage, file, source, prompt versions, Git commit, review status |
| `design/` | Exported planning conversations (text only), added by Ali through `export_trajectory.py design` |
| `coding-agent/stage-NN/prompt.md` | The verbatim instructions given to the coding agent for that stage, with timestamps |
| `coding-agent/stage-NN/sessions/` | Sanitized coding-agent session transcripts for that stage |
| `coding-agent/stage-00/setup-NN-*` | Repository-setup prompts (verbatim) and outcome records (agent-written summaries, labelled as such) |
| `coding-agent/stage-NN/outcome.md` | The agent's own summary of a stage's work, decisions, deviations and test results. It is labelled as agent-written and is not a verbatim record; the stage's `prompt.md` is the verbatim record. Stage 0 uses `foundation.outcome.md` and `setup-NN-*.outcome.md` |
| `api/calls.jsonl` | Sanitized runtime Gemini interaction records (added in stage 4) |

## Record types

1. **Reusable runtime prompts** live in `source/prompts/`, versioned in `prompts/CHANGELOG.md`.
2. **Runtime Gemini interactions** are written locally to `source/logs/llm_calls.jsonl` by `interaction_log.py`, one line per attempt, then exported in sanitized form.
3. **Development interactions** are the planning conversations and the coding-agent sessions for every stage.

## How to follow one bill's history

Every runtime record carries a `bill_request_id`. All requests for one bill (extraction, retries, schema repair, provider re-extraction, cache hits) share it, and `parent_record_id` links each repair or retry to the attempt it follows. Filter `api/calls.jsonl` by `bill_request_id` to see the full sequence.

## Prompt versions and Git tags

Each prompt file starts with a header that names its version, for example `extraction-v1`. `source/prompts/CHANGELOG.md` has one row per version with the date, stage, reason and file hash. The frozen extraction prompt is tagged `prompt-v1` in Git. Runtime records carry the prompt name, version and hash.

## What is sanitized, and why

`export_trajectory.py` removes images and base64 data, absolute home paths, secret patterns and any listed identifier values, and marks each redaction as `[REDACTED:<reason>]`. Everything else is kept verbatim. Records are never fabricated, reconstructed or paraphrased as if verbatim. When something was not captured, `INDEX.md` gets a gap entry.

## What an export omits, with counts

A raw Claude Code session is a JSON-lines file with more than the conversation. `export_trajectory.py transcript` keeps the conversation and leaves a labelled **Export notes** block at the top of each exported file that says what it dropped, with counts:

- **Entries omitted** because they are not conversation messages (for example attachments, queue operations, file-history snapshots, API request bookkeeping and titles). The note lists each entry type and how many were dropped.
- **Content blocks replaced by a marker**: model thinking blocks and other unsupported block types become `[REDACTED:unsupported_block:<type>]`, and image blocks become `[REDACTED:image]`. The note lists each type and count.
- **Text redactions by reason**: images and base64, secret patterns, absolute paths, the raw response field, and any literals from `--redact-list`.

Plain-text exports (such as the planning chat) say that nothing was omitted at the structure level, and list only the text redactions. The Export notes block is added by the tool and is not part of the original record.

Before anything is written, the export scans its own sanitized output with the same privacy rules `check` uses. If anything is still found, the export is refused, and nothing is written or indexed. After writing, the whole trajectory is checked and any error makes the command fail.

`check` looks for the raw response field as a JSON key followed by a value (`"<name>": ...`). It does not flag the phrase in prose, or the bare key quoted in text with no value after it, so records can still discuss the field.

## Review status

New records start as `sanitized-pending-review`. Only Ali sets `reviewed`, and only reviewed records are committed. `python export_trajectory.py check` enforces the structure and privacy rules and lists pending records as warnings. `check --strict` also fails on any record that is not reviewed; it runs at stage 11 and before submission.
