<!-- mf:status=DONE -->
# Tablet interrogation

Viewports in this document: **768x1024** (iPad portrait, the `md` boundary) and
**1024x768** (iPad landscape / small touch laptop, the `lg` boundary). Both are
touch-capable, so they are the widths where "desktop-looking layout, finger
input" collide — which is exactly where a sub-44px control becomes a real
problem rather than a theoretical one.

## 768x1024 — the `md` boundary

This is the most interesting width in the application, because two breakpoints
resolve at almost the same place.

| Property | Value | Correct? |
|---|---|---|
| Hamburger visible? | **no** — `md:hidden` at 768px | correct per intent |
| Horizontal nav visible? | **yes** — `md:flex` | correct per intent |
| Docs sidebar visible? | no — `lg:block` (1024px) | correct |
| "Browse documentation" visible? | yes — `lg:hidden` | correct |
| TOC visible? | no — `xl:block` (1280px) | correct |
| Header height | 36px | **defect** |
| Horizontal overflow | none | pass |
| Sub-44px targets | 17–92 depending on route | **defect** |

The breakpoint handover itself is flawless: at 767px the user has a hamburger
and no horizontal nav; at 768px the hamburger disappears and the horizontal nav
appears. There is no width at which both or neither is available.

**But the resulting state is the worst of both worlds for touch.** At 768px the
nav links are rendered as `Button size="sm"` (32px tall) laid out horizontally,
and the *drawer* is gone — so on an iPad in portrait the user is tapping 32px
targets in a 36px header with a finger. There is no fallback to the larger
drawer links.

This is a design-boundary observation worth recording: the `md` breakpoint is a
reasonable desktop/mobile split for *pointers*, but a 768px touch device gets the
pointed-at layout with none of the touch affordance. The mitigation is not to
move the breakpoint (that would regress 768px laptops and tablets in landscape
that genuinely want the horizontal bar) — it is to make the controls big enough
at that width.

## 1024x768 — the `lg` boundary

| Property | Value | Correct? |
|---|---|---|
| Docs sidebar visible? | **yes** — `lg:block` | correct |
| "Browse documentation" hidden? | yes — `lg:hidden` | correct |
| TOC visible? | no — `xl:block` (1280px) | correct (deliberate) |
| Header height | 36px | **defect** |
| Sticky sidebar offset | `top-14` (56px) under a 36px header | 20px gap |
| Horizontal overflow | none | pass |
| Sub-44px targets (`docs-reference`) | **109** | **defect** |
| Sub-44px targets (`docs-getting-started`) | 60 | **defect** |

At 1024x768 the reader is two-column (sidebar + prose). Adding the TOC here
would squeeze the prose column to ~430px, so hiding it until 1280px is the right
call and should be preserved.

The sub-44px counts climb steeply at `lg` because the sidebar appears: 43→60 on
`getting-started`, 38→55 on `guides-scopes`, 92→109 on `reference`. Every one of
those extra targets is a 240×36 sidebar link — 36px tall, 8px short of the
guidance, multiplied by the number of pages in the tree.

## Cross-tablet observations

1. **No breakpoint defects.** The `md` and `lg` handovers are correct in both
   directions. Nothing here needs restructuring.
2. **No horizontal overflow at either width**, including the dense reference
   page.
3. **The header defect is width-independent.** 36px at 768, 36px at 1024, 36px
   at 1920. It is not a responsive failure; it is a missing declaration, which
   is why it appears at every viewport and why desktop shows it too.
4. **Touch sizing is the tablet's real problem.** A tablet is the device class
   with the largest population of "desktop layout, finger input" users, and it
   gets the smallest controls in the system.
5. **The search dialog fails here too**, but less severely than on phones: at
   1024x768 the empty-state dialog (962px) still exceeds the 768px content
   height, so the same off-screen-input problem occurs on a landscape iPad.

## Tablet-specific checks driven with touch

| Check | 768x1024 | 1024x768 |
|---|---|---|
| Tap "Browse documentation" opens docs drawer | OK | n/a (hidden) |
| Docs drawer scrolls to bottom (17 links) | OK — 756/826 client/scroll | n/a |
| Tap horizontal nav links | OK | OK |
| Tap category in sidebar (doc page navigates) | n/a | OK |
| Tap version switcher | OK — menu 264×136 inside viewport | OK |
| Tap copy-code control | OK (28×28 target) | OK |
| Open search with touch | OK | OK |
| See search input | **FAIL** | **FAIL** |
| Rotate portrait→landscape | layout reflows correctly | layout reflows correctly |

## Orientation

Rotation was checked at both widths. Because every layout decision is a CSS
breakpoint and there is no JavaScript viewport detection in use (the
`useIsMobile` hook has no importers), orientation change produces a correct
reflow with no stale state, no drawer left open in the wrong mode, and no
hydration mismatch. This is a genuine strength of the current approach and any
proposal must preserve it: **introducing JavaScript breakpoint detection would
be a regression.**

The one caveat: if a user opens the primary drawer at 767px and rotates to
768px, `md:hidden` on the trigger does not close the already-open Radix dialog.
The drawer remains open over a layout that no longer offers a way to open it —
still closable by tapping the overlay or Escape, so not a trap, but worth noting
for Phase 6. Not reproduced as a finding because it requires a mid-interaction
rotation.

## Summary

| ID | Finding | Severity | Note |
|---|---|---|---|
| T-a | Header 36px at both tablet widths | same as M1/D1 | one root cause |
| T-b | 109 sub-44px targets on `reference` at 1024x768 | P1 | sidebar links at 36px |
| T-c | Search input off-screen at both widths | same as M3 | |
| T-d | 768px touch device gets smallest controls | P2 | design-boundary observation |
| T-e | Breakpoint handovers | **PASS** | do not change |
| T-f | Orientation reflow | **PASS** | do not change |

No tablet-specific defect exists beyond the shared root cause and the shared
touch-sizing problem.
