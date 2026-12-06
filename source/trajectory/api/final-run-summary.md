# Final run summary (metadata only)

Written by the coding agent, 2026-12-06. No prompts, responses, bill values or image data are included here; the raw log stays in `source/logs/llm_calls.jsonl` (local, not committed). `export_trajectory.py` has no `api` command, so this summary was written by hand from the log counts.

- Model: `gemini-3.5-flash-lite` (one model for everything below).
- Training evaluation (5 training bills, stage label `final-train`): 11 real requests, 8 extraction attempts (3 failed schema validation) and 3 schema repairs, all repairs ok. Level 1 accuracy 97.1% (101 of 104 slots correct or correctly null) in the first report; after the owner's LESCO_0006 arrears correction it is 102 of 105 (97.1%), report `source/eval/reports/747c14ba-797b-449b-b5ee-aedea8b3cc93.json`.
- Test batch (10 test bills, run `71cf8ddb-031f-4307-846f-bdc53132acfe`, stage label `final`): 10 cache hits, 0 new requests, verification passed.
- Calls used in this task: 11 of the 20 allowed.
