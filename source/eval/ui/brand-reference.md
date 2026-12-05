# UI design tokens and brand reference

Stage 09d record. Updated 2026-12-06. **Review status: not yet reviewed.**

## Source

The colour tokens are the **owner-approved design handoff** (Ali, 2026-12-06): *10Pearls Design System (Indigo), Product UI
layer, owner-approved (Ali, 2026-12-06)*. `eval/ui/design-handoff/tokens.css` stores the values, `theme.COLOR_VALUES` mirrors
them and `tests/test_theme.py` checks that the two agree. The tokens are not extracted from a website, and nothing here claims
a site was read. The earlier Pulse-based table (2026-12-05) and the 2026-12-05 owner palette are superseded and removed.

Fonts: the system stack `-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif`. No web font is
requested and none is bundled; the app works offline.

## Tokens

| Token | Value | Use |
|---|---|---|
| `--ps-amethyst` | `#201b4e` | sidebar, hero |
| `--ps-amethyst-active` | `#2b2c88` | active and hover navigation item |
| `--ps-on-amethyst` | `#fdfcfd` | text on amethyst |
| `--ps-on-amethyst-muted` | `#b5b2bc` | muted text and icons on amethyst |
| `--ps-on-amethyst-accent` | `#99a5f9` | active navigation icon, hero highlight word |
| `--ps-primary` | `#4f50d8` | buttons, active tab underline, current-month bar |
| `--ps-primary-hover` | `#3d3eb0` | hover, chip text on the soft tint |
| `--ps-primary-soft` | `#eef0fe` | icon tiles, KE chip, secondary hover, drop-zone hover |
| `--ps-primary-border-hover` | `#6366f1` | hover border only, never text |
| `--ps-focus` | `#dde1fd` | 3px focus halo |
| `--ps-chart-bar` / `-hover` | `#bbc3fb` / `#7787f5` | history bars (the hover colour is not wired, see below) |
| `--ps-canvas` | `#eeedef` | page background |
| `--ps-surface` / `-subtle` | `#fdfcfd` / `#f9f8f9` | cards and inputs / skeletons |
| `--ps-border` / `-subtle` / `-strong` | `#dcdbdd` / `#e4e2e4` / `#c8c7cb` | card borders / row dividers / drop zone and input outline |
| `--ps-text` / `-body` / `-muted` | `#211f26` / `#47454e` / `#6f6d78` | headings and values / body and all secondary text on the canvas / meta text on cards only |
| `--ps-success` `-bg` `-dot` | `#166e65` `#e8f7f5` `#2aa69a` | success; the dot is never text |
| `--ps-warning` `-bg` | `#7a4e09` `#fef7ec` | warning |
| `--ps-danger` `-bg` | `#c42828` `#ffeeee` | error |
| `--ps-chip-ke` `-bg` | `#3d3eb0` `#eef0fe` | KE chip, "blue" tint |
| `--ps-chip-lesco` `-bg` | `#166e65` `#e8f7f5` | LESCO chip, "teal" tint |
| `--ps-chip-iesco` `-bg` | `#7a4e09` `#fef7ec` | IESCO chip, "amber" tint |

## Contrast (WCAG 2.1, computed by `theme.check_contrast`)

All pairs in use pass: body text 8.07 on the canvas and 9.20 on a card; headings 13.96 and 15.92; meta text 4.96 on a card;
white on primary 5.91 (hover 8.16); text on amethyst 15.45, muted 7.57, accent 6.85; text on the active item 11.28; chip,
success, warning and error text 5.08 to 7.37 on their backgrounds; the focus line (primary) 5.91 on a card, 5.18 on the canvas,
and white on amethyst 15.45.

Below the usual minimum, as the handoff states, and **pinned by a test** (none of them carries text):

| Pair | Ratio | Handling |
|---|---|---|
| meta text on the canvas | 4.35 | never used there; page-level text uses `--ps-text-body` |
| white on `#6366f1` | 4.36 | never used; that colour is a hover border |
| status dot on a card | 2.92 | a dot with words beside it |
| card border | 1.35 | decorative hairline (SPEC §15.7 asks 3:1 for UI boundaries; the design chose a hairline) |
| input and drop-zone outline | 1.64 | decorative |
| focus halo alone | 1.26 | a 2px primary line is added inside the halo so the focus indicator is 5.9:1 |
| chart history bar | 1.67 | the bars are labelled by axis and tooltip, not by colour alone |

No pair needed a darker step, so no colour was substituted.

## Deviations from the handoff (Streamlit forces them)

Listed in `eval/ui/README.md` and in the Stage 09d outcome record.
