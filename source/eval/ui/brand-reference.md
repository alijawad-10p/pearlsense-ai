# UI design tokens and brand reference

Stage 18 record. Updated 2026-12-05. **Review status: not yet reviewed.**

## Source and its limits

- Reference: **https://pulse.10pearls.com/v2/home** (10Pearls Pulse, a subdomain). Ali directed that Pulse be treated as a valid
  10Pearls design-system reference (2026-12-05). SPEC §15.1 names https://10pearls.com/ instead; that host could not be
  reached from the development machine (see `trajectory/coding-agent/stage-18/outcome.md`, entries 3 and 4).
- Retrieval: read by Ali in his own browser, timestamp `2026-12-05T16:41:50.163Z`, relayed as text (JSON of the `:root` custom
  properties plus the computed style of five elements). I did not open the site or the stylesheets myself, so the
  **stylesheet URLs were not captured** and the values are second-hand. Treat "source" below as the page URL plus the CSS
  variable or selector Ali reported.
- The page uses **Bootstrap** (`--bs-*`) and a **PrimeReact** theme (`--surface-*`, `--primary-*`, `--blue-*`). Framework palette
  values are not treated as brand tokens unless something in the data shows the site itself using them.

## Resolved tokens (evidence supports them)

| Token | Value | Source (selector / variable) | Kind |
|---|---|---|---|
| `--ps-white` | `#ffffff` | white | exact, not a brand value |
| `--ps-surface` | `#eff3f8` | `:root --surface-ground` | exact value, mapped by role (page background) |
| `--ps-surface-raised` | `#ffffff` | `:root --surface-card` (also `--surface-section`, `--surface-overlay`, `--bs-body-bg`) | exact value, mapped by role (cards) |
| `--ps-border` | `#dfe7ef` | `:root --surface-border` | exact value, mapped by role (borders) |
| `--ps-text` | `#212529` | `footer` computed `color: rgb(33, 37, 41)`; `:root --bs-body-color` | exact value, mapped by role (body text) |

Why these four are accepted although the page is framework-built: `--surface-ground #eff3f8`, `--surface-border #dfe7ef` and
`--surface-hover #f6f9fc` are slightly cool and **differ from the stock PrimeReact values** (`--surface-b #f8f9fa`,
`--surface-d #dee2e6`, both still present in the same `:root`), so they look like the site's own theme. `#212529` is also
Bootstrap's default text colour, so it is the **weakest** of the five: it is observed in use (footer) but may be inherited rather than
chosen. Ali to confirm.

## Observed but not mapped

| Observed | Source | Why it is not a token |
|---|---|---|
| `#212121` | `nav a` and `h2` computed `color` | heading/navigation text; no token for it, and near-black rather than navy. Candidate for `--ps-navy` only if Ali says so |
| `#3B82F6` (+ `--blue-600..900`, `--primary-500..900`) | `--primary-color`, `--blue-500`, `--primary-500` | the PrimeReact primary and its generated ramp; Tailwind's blue-500. No element in the sample uses it |
| `#2621F6` | `--bs-primary` | the Bootstrap primary override; no element in the sample uses it |
| `#9a9ae2` | `svg` computed `color` (feather icon) | the only coloured element found; a light periwinkle that matches neither blue. Not enough to define an accent |
| `#495057`, `#6c757d` | `--text-color`, `--text-color-secondary` | PrimeReact/Bootstrap default text greys; not seen on any sampled element |
| `#198754`, `#0dcaf0`, `#ffc107`, `#dc3545` | `--bs-success/info/warning/danger` | stock Bootstrap status colours, not brand; also no tinted backgrounds exist to pair them with (none are generated) |
| `0 0 0 .2rem #BFDBFE` | `--focus-ring` | PrimeReact focus ring, a light blue tint of the primary |
| `#a0c4b8` | `--bs-secondary` | Bootstrap secondary override, a muted green; no element uses it |

**Primary colour.** `#3B82F6` and `#2621F6` compete. Neither appears as a computed background in the sample (the button selector
matched an unstyled element: `background rgba(0,0,0,0)`, `color #212529`, weight 600), so actual use is not established. The two are
also different in kind: `#3B82F6` is the component framework's primary, `#2621F6` Bootstrap's. **The brand primary is UNVERIFIED.**
`--ps-navy`, `--ps-navy-strong` and `--ps-accent` stay unset.

## Unresolved tokens (UNVERIFIED, report to Ali)

`--ps-navy`, `--ps-navy-strong`, `--ps-accent`, `--ps-text-muted`, `--ps-text-subtle`, `--ps-success`, `--ps-success-bg`,
`--ps-warning`, `--ps-warning-bg`, `--ps-danger`, `--ps-danger-bg`, `--ps-info`, `--ps-info-bg`, `--ps-focus`.
`--ps-accent-2` is optional in the SPEC and stays unset. SPEC §15.1 describes the neutrals and semantic colours as chosen to
harmonize with the brand; the data holds no tint or secondary-text value that is not a framework default, and none was derived.

To resolve: a computed style from the real primary call-to-action, an active nav item, a link and body paragraph (all on a
rendered page), and, for the status colours, a decision to accept the Bootstrap values or supply others.

## Typography

- `"Proxima Nova", sans-serif` is the font of every sampled content element (`--bs-body-font-family`, `--bs-font-sans-serif`,
  and the computed `font-family` of nav, heading and footer). Sizes seen: body 16 px, footer 14 px, `h2` 36 px / 700, button 16 px / 600.
  Pulse also lists a system stack in `--font-family` (`-apple-system`, `BlinkMacSystemFont`, Segoe UI, Roboto, Helvetica, Arial, sans-serif).
- Decision (Ali, 2026-12-05): use Proxima Nova as the **reference only**, no font file downloaded or bundled. `--ps-font-family` is
  `"Proxima Nova", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif`, so Proxima Nova applies only where the reader has it installed; the system stack
  covers everyone else. No `@font-face`, `@import` or font URL exists. Licensing: Proxima Nova is, to my understanding, a commercial
  typeface (SPEC §15.1 asks for freely licensed fonts or a documented open-source fallback); the system stack is the fallback.
  Not verified.
- The 12/14/16/20/24/32 type scale stays the SPEC's. Pulse's 36 px `h2` is not adopted.
- Not adopted from the data: `--border-radius: 6px` matches the SPEC's 6 px control radius (no change needed).

## Scale values taken from the SPEC (unchanged)

Type 12/14/16/20/24/32 px; spacing 4, 8, 12, 16, 24, 32, 48, 64 px; radius 6 px controls and 12 px cards; 1 px borders; content width
1200 px; transitions 150 ms. **Shadows:** the SPEC gives only the geometry as an example (`0 1px 2px`, `0 4px 16px`, "low opacity");
the code uses `rgb(0 0 0 / 6%)` and `rgb(0 0 0 / 8%)`, an implementation choice that needs Ali's confirmation. The sampled
elements show `box-shadow: none`.

## Contrast (WCAG 2.1 AA, SPEC §15.7), computed by `theme.check_contrast()`

| Pair | Used for | Needs | Ratio | Result |
|---|---|---|---|---|
| `--ps-text` on `--ps-surface` | body text on page | 4.5:1 | 13.84:1 | PASS |
| `--ps-text` on `--ps-surface-raised` | body text on card | 4.5:1 | 15.43:1 | PASS |
| `--ps-text-muted` on `--ps-surface-raised` | secondary text on card | 4.5:1 | n/a | UNVERIFIED (a token has no value) |
| `--ps-text-subtle` on `--ps-surface-raised` | tertiary text on card | 4.5:1 | n/a | UNVERIFIED (a token has no value) |
| `--ps-white` on `--ps-navy` | white text on navy | 4.5:1 | n/a | UNVERIFIED (a token has no value) |
| `--ps-white` on `--ps-navy-strong` | white text on dark navy | 4.5:1 | n/a | UNVERIFIED (a token has no value) |
| `--ps-navy` on `--ps-surface-raised` | navy text on card | 4.5:1 | n/a | UNVERIFIED (a token has no value) |
| `--ps-success` on `--ps-success-bg` | success text on tint | 4.5:1 | n/a | UNVERIFIED (a token has no value) |
| `--ps-warning` on `--ps-warning-bg` | warning text on tint | 4.5:1 | n/a | UNVERIFIED (a token has no value) |
| `--ps-danger` on `--ps-danger-bg` | error text on tint | 4.5:1 | n/a | UNVERIFIED (a token has no value) |
| `--ps-info` on `--ps-info-bg` | information text on tint | 4.5:1 | n/a | UNVERIFIED (a token has no value) |
| `--ps-border` on `--ps-surface-raised` | card boundary | 3.0:1 | 1.25:1 | FAIL |
| `--ps-focus` on `--ps-surface` | focus ring on page | 3.0:1 | n/a | UNVERIFIED (a token has no value) |
| `--ps-focus` on `--ps-surface-raised` | focus ring on card | 3.0:1 | n/a | UNVERIFIED (a token has no value) |

**Failure reported, not adjusted:** `--ps-border` `#dfe7ef` on the white card is **1.25:1** (and 1.12:1 on `--ps-surface`),
below the 3:1 SPEC §15.7 sets for UI boundaries. It is Pulse's own decorative hairline. Options for Ali: accept it for decorative
card edges and require a stronger value only for form-control boundaries, or choose a darker border.

Informational ratios of observed values that were **not** adopted (against white): `#3B82F6` 3.68:1 (white text on it also 3.68:1,
below 4.5:1 for normal text); `#2621F6` 7.98:1; `#183462` 12.31:1; `#495057` 8.18:1; `#6c757d` 4.69:1 (4.21:1 on `#eff3f8`);
`#212121` 16.10:1; `#198754` 4.53:1; `#dc3545` 4.53:1; `#ffc107` 1.63:1; `#0dcaf0` 1.96:1; `#BFDBFE` focus tint 1.42:1 (fails the 3:1 focus
requirement); `#9a9ae2` 2.59:1. So `#3B82F6` cannot carry white button text at AA, and the stock `--focus-ring` colour cannot serve as
`--ps-focus`.

## Accessibility record still open

Pairs involving an unresolved token are listed `UNVERIFIED`; none is passed by default. Keyboard focus visibility cannot be
confirmed until `--ps-focus` exists.
