# Prompt changelog

Every change to a prompt file bumps its version and adds a row here (SPEC §9.5). The hash is the SHA-256 of the whole file. `tests/test_prompts.py` fails if a file's hash differs from the latest row for its version.

| version | date | stage | reason | sha256 |
|---|---|---|---|---|
| extraction-v0 | 2026-12-05 | 0 | Placeholder header, not yet written | 21592b04a610f57d41cec8b36480c20c87ec1885e555392b7d626936fcc7d133 |
| schema_repair-v0 | 2026-12-05 | 0 | Placeholder header, not yet written | 470f360619566c73dbf6648e9782ea35dec27cda158baf01253c0601ce358e07 |
| freeform-v0 | 2026-12-05 | 0 | Placeholder header, not yet written | 49ab419050b812521d2985b9e531d618d92eaa4c02ba2331282fd5330efe36e2 |
| extraction-v1-draft | 2026-12-05 | 4 | SUPERSEDED, never used for any request: the pre-request draft of extraction-v1, whose Core Rule 5 said to ignore all handwriting, conflicting with decision A7. Kept for the record only | b142c491c4b1fbaf02f9f78b8a8a753876675d30de3599e7a19f69082fa0730a |
| extraction-v1-draft-2 | 2026-12-05 | 4 | SUPERSEDED, never used for any request: second pre-request draft, with the first A7 wording of Core Rule 5. Replaced by the final wording below. Kept for the record only | 59ff4fb2930963a37552bf695697575edef2f1d58292b786c99a023f25ca695d |
| extraction-v1 | 2026-12-05 | 4 | First real extraction prompt for `ExtractedBill` (SPEC §9.2), frozen before any API call. Transcribe only printed values, exact signs, null for missing or doubtful values, no inference or arithmetic. Core Rule 5 final wording (decision A7): clearly readable bill-relevant handwritten numbers are kept; handwriting that obscures a printed value gives null with `handwriting_present`; a stamp that obscures one gives null with `stamp_overlaps_values`; identifying handwriting and non-bill annotations are ignored; circles and ticks do not change a printed value; PAID and bank stamps, photo overlays and watermarks are never a source of bill values. Not tuned on any bill or result | 8fcefb3edacdd881389b8115bc21a08dbc25518e1da246617d4741edc5aa4c69 |
| schema_repair-v1 | 2026-12-05 | 7 | First real schema-repair prompt (SPEC §9.4): return the full corrected JSON, change only what the listed errors (field path and error type only) require, follow the extraction rules, use null rather than guess. Written from SPEC §9.4 only, not tuned on any bill or response | 926ebe0855ca1fb0f2f5a4f082390ed30998a55697b89b7c581877e15ce33ec2 |
