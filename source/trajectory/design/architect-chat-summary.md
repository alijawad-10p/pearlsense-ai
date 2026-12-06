# Architect chat summary

**Summary written by owner and coding agent; raw chat not included because it contains bill details.**

Written 2026-12-06 from the repository record (SPEC §21 decisions, change log, stage prompts and outcomes). Where the record does not say what alternative was considered or why, the cell says "not recorded" and is left for the owner to complete. Nothing here is reconstructed from memory of the chat.

| Area | Decision | Alternative considered | Reason |
|---|---|---|---|
| Architecture | One pipeline for app and batch: decode, mask, extract, validate, check, normalize, Level 1 projection, Level 2 answers in code (SPEC §21.1 items 1, 2, 15). | Separate code paths for the UI and the batch run; the model writing the answers. | One path means the UI and the CSVs cannot disagree; code-built answers are deterministic and checkable. The model reads the bill and does no arithmetic. |
| Extraction | Direct Gemini multimodal extraction under a strict schema, validated locally with Pydantic (items 3, 5). | OCR first, then parsing the text. | Local OCR is used only to find personal details for masking, never to produce values (item 3). Other reasons not recorded. |
| Privacy model | Mandatory local masking (Tesseract OCR and rules propose regions, Pillow masks), a person approves the masked preview, fail closed, originals never sent or committed (items 17, 18, 27). OCR is assistive only; zero detections never skip review (stage 10e). | Manual box drawing for every image; sending unmasked images; only pre-reviewed images (decision 25, superseded). | Practical PII reduction with the owner as the control. Detection limits are stated in the UI and README. Free-tier data-use terms were the main driver for masking. |
| Level 2 D1 | History window is the 12 months before the bill month, current month excluded. | Include the current month. | Keeps "last 12 months" comparable across providers. |
| Level 2 D2 | Q7 reports season totals and monthly averages. | Totals only. | Months used can differ between seasons, so averages are fairer. |
| Level 2 D3 | Q10 uses the same month last year, with a 3-month average as a cross-check, no arbitrary threshold. | A fixed threshold or a trend model. | No tariff or forecasting model is allowed; the cross-check shows the uncertainty. |
| Level 2 D4 | Q11 averages the printed bills, disclosing arrears limits and sample size; the current bill is excluded (A6). | Reconstruct balances; include the current bill. | Balances cannot be rebuilt from the printed data. |
| Level 2 D5 | Q12 answers both readings of "last month", no hypothetical tariff calculation. | Pick one reading. | The question is ambiguous; no tariff data is allowed. |
| Level 2 D6 | Q9 uses the current month and the two before it. | A longer window. | Matches "recent trend"; "mixed" when steps disagree. |
| Model choice | Final and default model `gemini-3.5-flash-lite`; allowed `gemini-3.5-flash`, `gemini-3.1-flash`, `gemini-3.1-flash-lite`; anything else fails at start-up (stages 10e, 10f). | An earlier larger model used for the first runs, kept as default. | That model hit the free-tier daily limit during testing; the owner chose to switch. One model for all CSVs. Accuracy of the final model on the test bills is not measured. |
| Design system | The owner-approved 10Pearls design handoff (Indigo), built only with Streamlit, custom CSS and Python components (stage 09d, decision 20). | A neutral Streamlit theme (the first 9a foundation). | The handoff matches the company identity. Details of the planning discussion not recorded. |
| IA simplification | Three pages: Decode a bill, Results (Overview, Questions, Level 1 JSON, Checks, History) and Batch; Privacy is a hidden page; old addresses redirect (stage 10d). | Dashboard, Bill details, Ask and Batch results as four pages (decision 26). | Content repeated across pages; one results page with tabs is simpler to follow. |
| Error UX | A title and one sentence per failure, details in the local log, buttons locked while a daily limit or rejected key applies (stage 10d). | Long messages with technical details on the page. | Users need the next step, not the stack trace; locking prevents repeated failing requests. |
| Packaging | `scripts/package_submission.py` builds `dist/submission.zip` from the two CSVs and git-tracked source only, and fails on wrong headers, ids, row counts, keys, non-allowed models or hard-coded answers (stage 10e). Docs moved to `source/docs/`. | Zipping the working folder. | Guarantees no `.env`, logs, cache or challenge data in the submission. |

## Owner notes

_Placeholder for the owner's notes: corrections, the alternatives and reasons marked "not recorded", and anything from the planning chat worth keeping._

