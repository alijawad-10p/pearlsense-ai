# Outcome: SPEC and implementation-prompt review (task 5)

Written by the coding agent (Claude Code) after the fact, separately from the prompt in `setup-05-spec-review.prompt.md`. It is a summary of the findings reported to Ali, not a transcript. These are the agent's reading of the documents, not verified facts about external services.

## What was done
- Read `SPEC.md` (all of it, sections 1 to 21 and the change log) and `IMPLEMENTATION_PROMPT.md` (all of it).
- Neither file was modified. No implementation was started. Nothing was staged or committed.

## Blockers
1. Privacy gate vs agent image viewing. `IMPLEMENTATION_PROMPT.md` stage 1a lets the agent draft mask boxes by viewing local previews, and stage 3 has it draft ground truth from the images. `SPEC.md` 3 (items 3 and 7) and 18.3 say originals never go to any model API and no agent may send a challenge image to an external model API to draft masks. Viewing an image in the coding agent sends it to an external model. A ruling is needed on who draws boxes and drafts ground truth.
2. Trajectory check vs commit rules. `SPEC.md` 16.5, 16.6 and 18.1 make `export_trajectory.py check` and `test_trajectory.py` fail on any record not marked `reviewed` and on files with no INDEX row, and require them to pass before commits that touch the trajectory. `IMPLEMENTATION_PROMPT.md` 5 (steps 5 and 7) expects `check` to report pending records and commits code anyway. Exemptions for `INDEX.md`, `README.md` and `.gitkeep` are not specified.
3. Schedule. The deadline is 6 December 2026, 11:59 PM PKT, and the session date is 5 December. The plan has about 15 stages, six hard stops that need Ali, and a manual review of 15 masks. `SPEC.md` 20 names only stage 10, N=3 runs and the demo as droppable.

## Decisions needed
- A1 (`SPEC.md` 11.5) affects charges on 5 of the 10 test bills. A2 (11.2) affects the time-of-use test bill KESC_0005. Neither can be scored without the organizer's answer to O2. A3, A4, A6 and A7 are also pending (21.2).
- Upload flow vs redaction gate (`SPEC.md` 3.4, 13.4, 15.4, 2.5). Only images with a reviewed entry can be processed, so the upload requirement works only for the 15 known images, and an organizer re-run on other images fails closed.
- Test-bill knowledge already shapes the design (4.2, 9.2 item 7, 13.3, 18.2), which weakens decision 14. Section 4 also describes handwriting and meter-photo overlays on test bills, which suggests the images were already shown to a model during planning (3.3). This is an inference. Confirm it and disclose it under the README data-use section.
- Policy for fixing prompt problems after seeing test-bill output (`IMPLEMENTATION_PROMPT.md` stage 5 and stage 8). The old LESCO layout has no training example (`SPEC.md` 18.4).
- Record format. The stage `prompt.md` with timestamps and `sessions/` (`SPEC.md` 16.4) differs from the `setup-0N-*` prompt and outcome files. Agent-written outcome files are not a SPEC record type. Stage names such as `1a` and `9b` do not fit `stage-NN`.
- `.gitignore` lacks `venv/` and `demo/raw/`, which `SPEC.md` 17 says it MUST include. Adding them is a spec-conformance fix; keeping the minimal file would need a recorded spec change (21.5).
- Navigation has four destinations (15.3) but there are six screens (15.4).

## Missing requirements and acceptance criteria
- No numeric accuracy or answer-quality target (A3 deferred; O2 and O3 unknown).
- No step to create the public remote and push before the deadline (`SPEC.md` 2.5, 19; `IMPLEMENTATION_PROMPT.md` 2.6).
- The trajectory review is last (stage 11) and gates the commit, so the final commit could lack the trajectory. A minimum fallback is needed.
- Test ground truth does not exist, and training ground truth is self-drafted. The only external anchor is the guide's KESC_0004 values, with the O1 label discrepancy open.
- `PrintedTotals` is a list of names with no types, and `Strict` is undefined (`SPEC.md` 7.1).

## Risks, complexity and unrealistic steps
- Strict regexes with `extra="forbid"` (`SPEC.md` 7.1, 13.1): one unexpected character in a label fails validation, then one repair, then the whole bill becomes null. Labels never reach Level 1.
- Large generated schema (`SPEC.md` 7.2); net-metering logic serves training bills only (4.2).
- Up to 9 API calls per bill (9.6) against unknown free-tier quotas (P2).
- UI acceptance (15.9) requires screenshots of every screen and state at 1440 px, plus contrast tests, brand scraping and a keyboard walkthrough, which is large next to CSV correctness.
- The trajectory sanitizer and per-stage session exports are about a day of work themselves.
- Stage ordering: `IMPLEMENTATION_PROMPT.md` stage 4 includes provider re-extraction, but `SPEC.md` 20 places the provider rule in stage 6. Stages 2, 6 and 7 are deterministic and can run while Ali reviews masks.
- Minor: `.gitkeep` in `output/` conflicts with "output contains only the two CSVs" (14). `.env.example` needs real values (2.5) but 17 has a model placeholder until stage 5. `git log` in `IMPLEMENTATION_PROMPT.md` step 0 fails on a repo with no commits. Stamp handling in `SPEC.md` 8.2 ("kept") vs 9.2 item 4 ("ignore") should be clarified.

## Not done
- No claims about Google or Gemini terms, SDK behavior or the live 10pearls.com site were checked. The documents mark these as to be proven in stages 1b and 9a.
