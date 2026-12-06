# Architect chat summary

**Summary written by owner and coding agent; raw chat not included because it contains bill details.**

Written 2026-12-06 from the repository record (SPEC §21 decisions, change log, stage prompts and outcomes). Cells that were "not recorded" were completed by the owner from the planning chat (2026-12-06). Nothing here is reconstructed by the coding agent.

| Area | Decision | Alternative considered | Reason |
|---|---|---|---|
| Architecture | One pipeline for app and batch: decode, mask, extract, validate, check, normalize, Level 1 projection, Level 2 answers in code (SPEC §21.1 items 1, 2, 15). | Separate code paths for the UI and the batch run; the model writing the answers. | One path means the UI and the CSVs cannot disagree; code-built answers are deterministic and checkable. The model reads the bill and does no arithmetic. |
| Extraction | Gemini vision with a JSON schema, one call per bill, validated locally with Pydantic (SPEC items 3, 5). | Local OCR plus regex rules; layout models. | Three providers with different layouts and Urdu text; OCR is too heavy for an 8 GB Mac; schema output is easier to validate. Local OCR is used only to find personal details for masking. |
| Privacy model | Mandatory local masking with reviewed regions and a mandatory approval; OCR detection is assistive only and zero detections never skip review; fail closed; originals never sent or committed (items 17, 18, 27; stage 10e). | Send pre-redacted bills as they are; rely on automatic detection alone; manual box drawing for every image. | The free tier may use submitted content; detection misses meter numbers and photos, so human review is the control. |
| Level 2 D1 | History window is the 12 months before the bill month, current month excluded. | Include the current month. | Keeps "last 12 months" comparable across providers. |
| Level 2 D2 | Q7 reports season totals and monthly averages. | Totals only. | Months used can differ between seasons, so averages are fairer. |
| Level 2 D3 | Q10 uses the same month last year, with a 3-month average as a cross-check, no arbitrary threshold. | A fixed threshold or a trend model. | No tariff or forecasting model is allowed; the cross-check shows the uncertainty. |
| Level 2 D4 | Q11 averages the printed bills, disclosing arrears limits and sample size; the current bill is excluded (A6). | Reconstruct balances; include the current bill. | Balances cannot be rebuilt from the printed data. |
| Level 2 D5 | Q12 answers both readings of "last month", no hypothetical tariff calculation. | Pick one reading. | The question is ambiguous; no tariff data is allowed. |
| Level 2 D6 | Q9 uses the current month and the two before it. | A longer window. | Matches "recent trend"; "mixed" when steps disagree. |
| Model choice | Final and default model `gemini-3.5-flash-lite`; allowed `gemini-3.5-flash`, `gemini-3.1-flash`, `gemini-3.1-flash-lite`; anything else fails at start-up (stages 10e, 10f). | A paid tier; stronger models outside the allowed list; an earlier larger model as default. | Challenge rules and free-tier quota limits (the earlier model hit the daily limit in testing); Lite is allowed and, with the checks catching misreads, sufficient. Its accuracy on the test bills is not measured. |
| Design system | The 10Pearls Design System (Indigo), Product UI layer, built only with Streamlit, custom CSS and Python components (stage 09d, decision 20). | An owner-made palette; tokens taken from the Pulse site; the neutral first 9a theme. | The organization's default design system is the real brand source. |
| IA simplification | Three pages: Decode a bill, Results (Overview, Questions, Level 1 JSON, Checks, History) and Batch; Privacy is a hidden page; old addresses redirect (stage 10d). | Separate Dashboard, Bill details and Ask pages (decision 26). | Ask and Bill details overlapped; one flow is clearer. |
| Error UX | A title and one sentence per failure; details in the local log and the README troubleshooting; buttons locked while a daily limit or rejected key applies (stage 10d). | Show technical details in the UI. | Users need what happened and when to retry, not stack traces; locking prevents repeated failing requests. |
| Packaging | A ZIP submission built by `scripts/package_submission.py` from the two CSVs and git-tracked source only; docs moved to `source/docs/` (stage 10e). | Submitting a link to a GitHub repository only. | The ZIP is the submission artifact; the guard checks headers, IDs, keys, model names and hard-coded answers before upload. The GitHub repository was made public later, after a release audit. |
| Validation | Strict Pydantic models, at most one schema repair, Decimal end to end. | Trust the model JSON; floats. | Exact money values; bad output fails visibly, never silently. |
| Level 2 answers | Deterministic code over the validated bill, not the model. | An LLM answers each question. | Reproducible and auditable, no extra calls or quota, no invented numbers. |
| Arithmetic checks | Checks flag differences and never overwrite values. | Auto-correct from totals. | Corrections could hide extraction errors; flags keep a human in the loop. |
| Cache | Cache keyed on image, prompt, schema and model hashes. | No cache. | Free-tier quota; repeatable runs; a batch resumes after an interruption. |
| UI framework | Streamlit. | A React front end. | Simplicity and time; a Python-only stack. |
| Fonts | System font stack. | Figtree and Inter web fonts. | Works offline, with no external requests. |
| Masking interaction | Drag-to-mask with an Altair brush selection; typed coordinates kept as an accessible fallback. | Typed coordinates only; a new canvas dependency. | Usable by non-technical people with no new dependency. |

## Owner notes

Reviewed by Ali on 2026-12-06. The decisions above match the planning discussion; the GitHub repo was made public after a release audit, and the ZIP remains the submission artifact.

