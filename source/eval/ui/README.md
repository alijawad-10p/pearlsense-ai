# UI manual QA checklist

Stage 9a (foundation and app shell). **Review status: not yet reviewed.** Run the app with
`cd source && .venv/bin/python -m streamlit run app.py`. Screenshots use empty states or mocked data only,
never a bill image (Ali's decision, 2026-12-05).

## Shell (stage 9a)

- [ ] The page opens on Dashboard with the PearlSense AI name (text only) and three status chips.
- [ ] The sidebar lists Dashboard, Bill details, Ask about this bill, Batch results; each opens its empty state.
- [ ] The sidebar footer shows the compact privacy notice; "Learn more" opens the full SPEC §15.6 wording.
- [ ] Streamlit's menu, Deploy button and status widget are hidden; the sidebar collapse control remains.
- [ ] Tab reaches every control with a visible focus ring (needs the `--ps-focus` value).
- [ ] At 1440, 1024, 768 and 390 px: no horizontal page scroll; the sidebar collapses on narrow screens.
- [ ] No navigation, page load or rerun starts a model call (check that `logs/` gains no interaction record).
- [ ] Blocked until values exist: colours, contrast and the "no default Streamlit styling" criterion
      (see `brand-reference.md`).

## Stage 9b (not started)

Screens, states, Q&A, batch and screenshots are listed in SPEC §15.4 and §15.9 item 3.
