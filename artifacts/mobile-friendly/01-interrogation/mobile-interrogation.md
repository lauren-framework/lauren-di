<!-- mf:status=DONE -->
# Mobile interrogation

Viewports in this document: **320x568**, **375x812**, **430x932** — all
driven as real touch devices (`hasTouch: true`, iPhone 12 descriptor, `tap()`
and not `click()`). Portrait only for measurement; orientation is covered in
`accessibility-observations.md`.

## The good news, stated first

At all three phone widths, across all 10 routes:

- **Viewport meta is correct**: `width=device-width, initial-scale=1`.
- **Zero horizontal overflow.** `scrollWidth === innerWidth` on every probe
  (30 of 30 at phone widths). This includes `/docs/0.1.0/reference`, which has
  wide tables, and `/` with the MCP playground rendering long JSON.
- **No heading-order skips** on any route.
- **No text below 12px** except inline `code` at 11.9px, which is the
  intentional `0.85em` inline-code treatment inside 14px prose.
- **Inputs are 16px**, so iOS does not zoom on focus.
- **Nested doc slugs work**: `/docs/0.1.0/guides/scopes` renders correctly at
  320px.

The base is genuinely solid. The problems are specific and geometric.

## M1 — The header is 36px instead of 56px

Measured at 320, 375 and 430: the `<header>` and its inner bar both compute to
36px (37px including the border). Declared: `h-14` (56px).

Cause: `.h-14` is absent from the compiled stylesheet. It is used only in
`src/components/site/site-header.tsx`, which `.gitignore:37` (`site/`) hides
from Tailwind's source scan.

Consequence on a phone: the header occupies 36px of a 568px-tall screen instead
of 56px. That is *more* room for content, so this specific symptom is
low-harm on mobile — its real cost is elsewhere (the drawer sizing and the
inconsistency with `top-14` offsets, which assume 56px). It matters more that
the header is **cramped**: at 320px the wordmark, hamburger, search and theme
controls are packed into a 36px band with no vertical padding.

## M2 — Both drawers are ~136px wide instead of 272–320px

The most visible mobile defect.

Measured on a 375×812 iPhone 12, after tapping the hamburger:

```
dialog : w 136.16  h 812   cssW "136.156px"  maxW "none"
  child: "flex flex-col gap-1.5 p-4"  w 135.16
    H2 : w 103.16  h 24        ← the sheet title
links  : 103 × 24 each (Docs, Get started, API, MCP)
```

Declared: `w-72 max-w-[85vw]` on the primary drawer, `w-80 max-w-[90vw]` on the
docs drawer. **All three utilities are absent** from the stylesheet, so the
drawer sizes to its widest content — a 103px `<h2>` plus `p-4` padding on each
side, giving 136px.

Note that `sheet.tsx` also contributes `w-3/4` and `sm:max-w-sm` to its side
variants, and **both of those do compile** (`.w-3\/4{width:75%}`,
`.sm\:max-w-sm{max-width:var(--container-sm)}` are both present in the
production stylesheet). So why is the drawer 136px rather than 281px (75% of
375)?

Because `tailwind-merge` runs at render time and removes the compilable
class in favour of the uncompilable one. Verified with the project's own
`tailwind-merge`:

```
twMerge('inset-y-0 left-0 h-full w-3/4 border-r sm:max-w-sm',
        'w-72 max-w-[85vw] gap-0')
  -> 'inset-y-0 left-0 h-full border-r sm:max-w-sm w-72 max-w-[85vw] gap-0'
                             ^^^^^^^ w-3/4 has been REMOVED
```

`w-3/4` and `w-72` are the same Tailwind group, so `twMerge` keeps only the
caller's `w-72` — which never reaches the stylesheet. Neither `w-72` nor
`max-w-[85vw]` compiles, so the element ends with **no width and no max-width
utility at all** and falls back to content width. `sm:max-w-sm` survives (a
different variant scope) but only applies at ≥640px, where the drawer is not
rendered at all.

This is the sharpest form of the defect: the ignored directory does not merely
lose its own utilities, it *deletes a utility that did compile*, through class
merging. A drawer that never had a width declaration would still have been
reachable; this one actively removes the correct fallback.

Consequence: a navigation drawer that covers 36% of the screen instead of 77%,
with 24px-tall links stacked in a narrow column. Four links fit, so the
workflow completes, but the drawer looks broken and every link is a small
target.

## M3 — The search dialog does not fit the phone screen

Measured on 375×812 in the **empty state** (the state a user sees immediately
after tapping search):

```
dialog: x16  y-75  w343  h962        viewport height 812
input : x53  y-74.5 w293 h48         ← 74px ABOVE the top edge
list  : y-26  h912    maxHeight: none
```

The dialog is 962px tall in an 812px viewport, vertically centred, so it starts
75px above the screen and ends 75px below it. **The search input is off-screen.**
A touch user taps the search button and gets a dialog whose input they cannot
see and cannot tap.

After typing a query the layout reflows to `top: 45, bottom: 767` with 11
results and becomes usable — but a touch user has no way to type, because the
field is unreachable.

Cause: `max-h-[400px]` on `CommandList` is absent; `cmdk` expands to content
height. Same root cause.

This is the single highest-harm finding in the run: it blocks the most-used
secondary workflow, on the device class that most needs search (a phone has no
visible sidebar).

## M4 — Touch targets are uniformly below 44×44

Sub-44px target counts by route at phone widths:

| Route | 320x568 | 375x812 | 430x932 |
|---|---|---|---|
| `docs-reference` | 92 | 92 | 92 |
| `docs-getting-started` | 43 | 43 | 43 |
| `docs-guides-scopes` | 38 | 38 | 38 |
| `docs-version` | 32 | 32 | 32 |
| `home` | 30 | 30 | 29 |
| `docs-changelog` | 22 | 22 | 22 |
| `contact` | 16 | 17 | 17 |
| `info` | 17 | 18 | 16 |
| `privacy-policy` | 15 | 13 | 15 |
| `not-found` | 13 | 13 | 13 |

The specific offenders, with their owners:

| Control | Size | Owner |
|---|---|---|
| Copy code block | **28 × 28** | `doc-copy-button` (`size-8`, absent) |
| Footer links | **16 px high** | `site-footer` |
| Drawer links | 24 px high | `mobile-nav` |
| Version menu items | 28 px high | `version-switcher` |
| Copy menu items | 32 px high | `doc-copy-button` |
| Hamburger, theme | 36 × 36 | `Button size="icon"` → `size-9` |
| Search trigger | 38 × 32 | `Button size="sm"` → `h-8` |
| Docs sidebar links | 240 × 36 | `docs-sidebar` |
| Hero CTAs | 125–154 × 40 | `app/page.tsx` |
| Version switcher | 232 × 38 | `version-switcher` |

All of these are properties of the design system's size scale (`h-8`/`h-9`/`h-10`,
`size-9`), not per-screen mistakes. Fixing them one call site at a time would be
~20 scattered overrides; fixing the scale is one change with a global effect.

## M5 — Content and reading experience

This is the part that needs no work, recorded so later phases leave it alone:

- Prose `14px`, `li` `16px`, `h1` `24px` at phone widths (`sm:text-3xl` upgrades
  it to 30px at ≥640px), `h2` `18px`, `h3` `20px`.
- Inline code wraps (`overflow-wrap: anywhere`); block code scrolls in its own
  box at 13px.
- Tables in the reference page wrap at 14px rather than overflowing.
- `html, body { overflow-x: clip }` is the last line of defence and it holds.
- Reading measure on a 375px screen is comfortable with `px-4` gutters.

**The phone reading experience is genuinely good** and is the strongest argument
that this is a fix-the-shell run rather than a redesign.

## M6 — The home page at 320px

The narrowest supported width:

- Hero CTAs measure 125×40, 154×40, 144×40 — all fit within 320px with gutters,
  none overflow, none wrap awkwardly.
- The hero heading, subhead and CTA stack cleanly.
- 30 small targets, essentially all in the header and footer.

No defect at 320px beyond M1 and M4.

## M7 — Console noise on mobile load

One console error observed: `Failed to load resource: net::ERR_TOO_MANY_REDIRECTS`,
plus some failed `_rsc` requests. This was **not** reproducible consistently and
did not affect rendering. Recorded as an observation for Phase 9 to re-check
rather than asserted as a finding — the probes all rendered correctly and the
content was present.

## Summary of mobile findings

| ID | Finding | Harm | Root cause |
|---|---|---|---|
| M1 | Header 36px not 56px | low on mobile, cosmetic | `.gitignore` → missing `.h-14` |
| M2 | Drawers 136px not 272–320px | **high** | same → missing `w-72`/`w-80`/`max-w-*` |
| M3 | Search dialog 962px, input off-screen | **critical** | same → missing `max-h-[400px]` |
| M4 | All targets < 44px | medium | design-system size scale |
| M7 | Intermittent redirect console error | unknown | not reproduced |
| — | Overflow, heading order, type sizes, reading | **pass** | — |

M1, M2 and M3 are one defect with three symptoms. M4 is independent.
