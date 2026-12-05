<!-- mf:status=DONE -->
# Navigation proposal

How navigation should behave after this work. The design is already correct; the
proposal is to make it render, then raise the parts a finger needs.

## Current navigation architecture (unchanged in structure)

Three mechanisms, chosen by breakpoint, all CSS-driven:

| Width | Primary nav | Docs tree | In-page TOC |
|---|---|---|---|
| < 768px | hamburger → `Sheet` drawer | "Browse documentation" → `Sheet` drawer | hidden |
| 768–1023px | horizontal links in header | "Browse documentation" → drawer | hidden |
| ≥ 1024px | horizontal links in header | sticky sidebar column | hidden |
| ≥ 1280px | same | same | sticky TOC column |

**This table does not change.** The breakpoint handovers are correct at both
`md` and `lg` — verified in both directions, and reflow on rotation is correct
precisely because there is no JavaScript viewport detection. Moving a breakpoint
would regress 768px laptops and landscape tablets, and adding JS detection would
break orientation handling. Both are rejected.

## NAV-1 — Primary drawer: restore its width

**Serves:** MF-004 (via ENH-002)

| Property | Declared | Today | Target |
|---|---|---|---|
| Width at 375px | `w-72` = 288px | 136.16px | 288px |
| Width at 320px | `max-w-[85vw]` = 272px | ~136px | 272px |
| Width at 430px | 288px | ~136px | 288px |
| Link height | — | 24px | ≥ 44px (ENH-004) |

Because `w-72` and `max-w-[85vw]` are both uncompiled, and `tailwind-merge`
deletes the working `w-3/4` fallback, the drawer ends with no width utility at
all. Restoring compilation restores the declared width, and the `85vw` cap then
does its job at 320px.

No change to the component's markup is required for this step — which is the
point. The drawer is designed correctly.

## NAV-2 — Docs drawer: restore its width and keep its scroller

**Serves:** MF-004

| Property | Declared | Today | Target |
|---|---|---|---|
| Width | `w-80` = 320px, capped `90vw` | content width | 320px |
| Scroller | `min-h-0 flex-1 overflow-y-auto` | client 756 / scroll 826 — works | same |
| Links | 17 pages | 240 × 36 | ≥ 44px tall |

The drawer's *scrolling* already works correctly (the `min-h-0 flex-1
overflow-y-auto` pattern is right, and 826 > 756 proves it engages). Only the
width is wrong. This is a good example of why the run should restore rather than
redesign: a working scroll container inside a broken-width panel.

## NAV-3 — Header: restore its height and expose the active section

**Serves:** MF-003, MF-008

| Property | Declared | Today | Target |
|---|---|---|---|
| Bar height | `h-14` = 56px | 36px | 56px |
| Sticky | `sticky top-0 z-40` | works | same |
| Active link | — | colour only, no `aria-current` | `aria-current="page"` + non-colour cue |

Restoring `h-14` also closes the 20px gap above the sticky docs asides, which
already use `top-14` (56px) — the two halves of one contract currently disagree,
and the header is the outlier.

The active-state change is additive and small, and follows the pattern already
correct at `docs-sidebar.tsx:57`.

## NAV-4 — Search: make the overlay reachable

**Serves:** MF-005

This is the one navigation change that is more than restoration.

| Property | Today | Target |
|---|---|---|
| Dialog height (empty) | 962px in 812px viewport | ≤ viewport |
| Input position on open | `top: −74.5` (off-screen) | `top ≥ 0`, visible, focused |
| Result list | `max-height: none`, 912px | scrolls inside the dialog, capped |
| Containment basis | none | `max-h-[calc(100dvh-2rem)]` |

Two steps:

1. **Restore `max-h-[400px]`** on the result list (ENH-002 does this by
   consequence).
2. **Bound the dialog itself** by `100dvh` rather than only by its content, so an
   unbounded result set or a collapsing browser chrome cannot push the input off
   screen again. `dvh` specifically, because `vh` is the unit that breaks when
   mobile browser chrome collapses — which is the same class of bug as the one
   being fixed.

**Why search matters more than its size suggests:** on a phone there is no
visible sidebar, so search is the *only* fast path into a 30-page documentation
tree. On desktop it is a convenience layered over a visible tree. Making it
unusable on the one device class that depends on it is the highest-harm finding
in the run.

## NAV-5 — What navigation must keep doing

Checklist for the regression pass. Every item was measured as correct today.

| Behaviour | Evidence today | Must hold |
|---|---|---|
| Drawer closes on navigation | `useEffect` on `pathname` | yes |
| Escape closes overlay | Radix default | yes |
| Overlay closes on backdrop tap | Radix default | yes |
| Focus trapped while overlay open | Radix default | yes |
| Focus restored on close | Radix default | yes |
| Dropdowns stay inside viewport | version menu `left 70 right 334` in 375 | yes |
| No hover-only affordance | every control focusable and labelled | yes |
| No gesture-only affordance | drawers opened by button | yes |
| Orientation reflow with no stale state | CSS-only, no JS detection | yes |
| No JS viewport detection introduced | `useIsMobile` has no importers | yes (or delete the hook) |
| Doc slugs and URLs unchanged | `/docs/0.1.0/guides/scopes` works at 320px | yes |

## Rejected navigation changes

| Change | Rejected because |
|---|---|
| Move the `md` breakpoint up so 768px tablets get the drawer | Would give 768px laptops and landscape tablets a hamburger they do not want; the real problem is 32px targets, fixed by ENH-004 |
| Add a swipe gesture to open the drawer | No feature may depend on a gesture; a button already exists and is correctly labelled |
| Replace the two drawers with one combined drawer | The split is correct: primary nav is global, docs tree is contextual. Merging them would put 17 doc links in the global menu |
| Show the TOC as a collapsible at phone widths | Adds a third overlay to a surface that reads well without it; the reader is already the strongest mobile surface |
| Use JavaScript `useIsMobile` to choose nav variants | Current CSS-only approach is why orientation and SSR work; the hook has no importers and should stay that way or be deleted |
| Make the horizontal nav scrollable at 768px | It fits; the problem is target size, not width |
