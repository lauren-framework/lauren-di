<!-- mf:status=DONE -->
# Reinterrogation

A second full interrogation of the changed application, run the same way as
Phase 1 (DOM inspection and measured geometry against a production build) so the
two passes are comparable. Nine routes, seven viewports, no reliance on the
component source.

Routes: `/`, `/docs`, `/docs/0.1.0/getting-started`,
`/docs/0.1.0/guides/scopes`, `/docs/0.1.0/reference`, `/changelog`, `/contact`,
`/privacy-policy`, `/info`.

## The stylesheet now contains the utilities that were missing

This is the check that distinguishes "fixed" from "looks fixed". It reads the
served CSS, not the source:

| Utility | Phase 1 | Now |
|---|---|---|
| `h-14` | 0 | 1 |
| `w-72` | 0 | 1 |
| `max-w-[85vw]` | 0 | 1 |
| `w-64` | 0 | 1 |
| `max-h-[400px]` | 0 | 1 |
| `100dvh` | 0 | 2 |
| `pointer-coarse` | 0 | 7 |
| `prefers-reduced-motion` | 0 | 1 |
| `size-8` | 0 | 1 |

Two stylesheets, 69,357 bytes total.

## Touch-target census, with visibility taken into account

The Phase 1 census counted every element in the DOM. This pass uses
`checkVisibility({checkOpacity, checkVisibilityCSS})` and skips elements outside
the scroll extent, so off-screen and hidden controls no longer inflate the count.

| Viewport | Pointer | Non-inline sub-44px | Inline prose links |
|---|---|---|---|
| 320x568 | coarse | **0** | 9 |
| 375x812 | coarse | **0** | 19 |
| 430x932 | coarse | **0** | 25 |
| 768x1024 | coarse | **0** | 27 |
| 1024x768 | coarse | **0** | 27 |
| 1280x800 | fine | 102 | 198 |
| 1920x1080 | fine | 104 | 206 |

**Every non-inline control on a touch pointer is now >= 44x44**, across all nine
routes. The mouse columns show the pre-existing desktop geometry, deliberately
unchanged.

This pass also corrected a false positive that the earlier census reported: a
207x24 `input` on `/contact` looked like an unfixed control. It is the spam
honeypot — `tabIndex={-1}`, inside `aria-hidden="true"`, inside an
`absolute -left-[9999px] h-0 w-0 overflow-hidden` wrapper. It is not reachable by
people and is correctly excluded from an accessibility census. No fix was needed
and none was made.

## What the second pass agrees with Phase 1 about

The properties that were already correct are still correct, so the fixes did not
trade one thing for another:

| Property | Phase 1 | Now |
|---|---|---|
| Viewport meta | `width=device-width, initial-scale=1` | unchanged |
| Inputs at 16px (no iOS focus zoom) | yes | yes |
| Horizontal overflow at 320px | 0 | 0 |
| Heading order | no skips | no skips |
| Landmarks (`header`, `nav[aria-label]`, `footer`) | present | present, plus a drawer nav that opens |
| Icon-button accessible names | present | present |
| `:focus-visible` ring | present | present |
| Hover-only information | none | none (and the copy button is now visible on touch) |
| Gesture-only feature | none | none |
| `overflow-x: clip` safety net | present | present |

## What the second pass found that Phase 1 could not

Phase 1 measured a broken shell, so some properties were unobservable. These are
new observations about the repaired app, not new defects:

1. **The header navigation renders at all.** It was one of the fourteen
   untracked files; at every desktop viewport it appeared only as the brand and
   a collapse breakpoint. With it present, four nav links are 32px tall under a
   mouse pointer — the count of sub-44px controls on mouse viewports is therefore
   higher than the Phase 0 baseline, because the baseline was measuring a shell
   with a missing header.
2. **The drawer now occupies 85–100% of the small-phone viewport.** 272px of
   320px. The remainder is the scrim, which closes the drawer on tap.
3. **The search dialog is reachable in landscape.** At 568x320 the input is at
   `y = 17` and the panel bottom is inside the viewport, so `Ctrl+K` is usable
   in a phone held sideways. Phase 1 recorded this surface as unusable there.

## Reinterrogation verdict

No new P0 or P1 defect was found in the changed app. The one apparent finding
(the 207x24 input) was a measurement artefact and is documented above rather
than silently dropped. The remaining open items are the ones already recorded as
out of scope: safe-area insets, a skip-to-content link, live-region announcement
of search result counts, and real-device / non-Chromium verification.
