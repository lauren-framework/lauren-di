<!-- mf:status=DONE -->
# Responsive architecture

The responsive architecture after this run. It is deliberately almost identical
to the architecture before it, because the architecture was not the problem.

## The architecture: one source of truth, CSS-only

```
Viewport width
   │
   ├─ CSS media queries (Tailwind breakpoint variants: sm 40rem, md 48rem,
   │                     lg 64rem, xl 80rem, 2xl 96rem)
   │     └─ decides every layout decision in the application
   │
   └─ No JavaScript viewport detection anywhere
```

This is the load-bearing property. The application branches on viewport **only in
CSS**, and there is no client-side layout state to desynchronise. The measured
consequences, which must be preserved:

- Orientation change reflows correctly with no stale state.
- Server and client render the same markup, so no hydration mismatch.
- There is no flash of a wrong layout before a JS measurement lands.

**`src/hooks/use-mobile.ts` exists but has no importers.** It is the only code
that would violate this architecture, and this run removes it rather than
adopting it.

## Breakpoint contract (unchanged)

| Breakpoint | Width | Enables | Disables |
|---|---|---|---|
| base | < 640px | stacked layout | — |
| `sm` | ≥ 640px | inline version badge, larger `h1`, `sm:` gaps/padding | — |
| `md` | ≥ 768px | horizontal header nav | hamburger drawer |
| `lg` | ≥ 1024px | docs sidebar column | "Browse documentation" drawer |
| `xl` | ≥ 1280px | in-page TOC column | — |
| `2xl` | ≥ 1536px | nothing currently used | — |

No breakpoint moves. The 768px boundary problem (a touch device getting the
pointed-at layout with 32px controls) is solved by raising control size, not by
moving the boundary.

## Layout regions

The application has four responsive regions, each with one owner:

| Region | Component | Responsive behaviour |
|---|---|---|
| Header | `site-header.tsx` | `md:` swaps hamburger for horizontal nav; fixed 56px height; sticky |
| Overlay layer | `mobile-nav.tsx`, `doc-search-dialog.tsx`, `version-switcher.tsx`, `doc-copy-button.tsx` | drawers below `md`/`lg`; fixed-position overlays |
| Content column | `app/**/page.tsx`, `components/markdown.tsx` | single column; `max-w-7xl` cap; prose measure |
| Docs chrome | `docs/[version]/layout.tsx`, `docs-sidebar.tsx`, `doc-toc.tsx`, `doc-pager.tsx` | sidebar at `lg`, TOC at `xl`, pager stacks below `sm` |

This separation is why the defect's blast radius was uneven: the header and
overlay layer live entirely in `src/components/site/` (ignored), while the
content column and docs chrome are split across tracked and ignored files, so
some of their utilities compiled via the tracked half.

## Containment hierarchy

A deliberate layering, from outermost to innermost:

```
html, body          { overflow-x: clip }              ← page-wide guard
  header            sticky top-0 z-40                 ← sticky, one stacking layer
  main
    aside (docs)    sticky top-14 max-h-[calc(100vh-3.5rem)]
    article
      pre code      overflow-x:auto                   ← block code scrolls here
      p code        overflow-wrap:anywhere            ← inline code wraps
  overlays          fixed z-50                        ← drawers, dialogs
```

Each level contains its own overflow, so a wide child never widens its ancestor.
This is measured working: 0 of 80 probes overflow, including the dense reference
page and long JSON in the playground.

**The change in this run:** the overlay layer gains its own vertical bound
(`dvh`-capped dialog), because it was the one layer without one. Every other
level keeps exactly what it has.

## Units policy

| Unit | Where | Why |
|---|---|---|
| `rem` | type, spacing, breakpoints | respects user font-size settings |
| `px` | borders, 1px hairlines | standard |
| `vw` | drawer caps (`max-w-[85vw]`) | relative to viewport, correct for a side panel |
| `%` | fluid widths | standard |
| `vh` | existing sticky aside max-heights (`calc(100vh-3.5rem)`) | **kept** — those elements are inside the scrollable document and the existing behaviour is measured correct |
| `dvh` | **new:** search overlay cap only | the overlay must track the visible viewport; `vh` is the wrong unit for a fixed overlay |

The `vh`-in-asides / `dvh`-in-overlay split is deliberate, not an oversight. The
asides live in the scrolling document where `vh` (large viewport) is acceptable
because the document itself scrolls; a fixed overlay cannot scroll the page to
reveal itself, so it must be bounded by the dynamic viewport.

## Stacking and overlay management

| Layer | z-index | Owner |
|---|---|---|
| Sticky header | `z-40` | `site-header.tsx` |
| Overlay backdrop / content | `z-50` | Radix portals |
| Toasts | library default | `ui/toast.tsx` |

Overlays render in portals at the document root, so they are not clipped by
`overflow-x: clip`. This is why the drawers and dialogs work at all despite the
containment rules — and it must not change.

## Scrolling behaviour

- The document scrolls normally; there is no scroll-hijacking.
- A Radix modal locks background scroll while open (library behaviour).
- The docs drawer and the search results each have an internal scroll region.
- The sticky header and sticky asides use native `position: sticky`, not JS.

## Failure modes this architecture prevents

| Failure | Prevented by |
|---|---|
| Page widened by wide content | `overflow-x: clip` + per-level containment |
| Layout flash on load | no JS measurement |
| Hydration mismatch | no client viewport state |
| Stale layout after rotation | CSS re-evaluates |
| Overlay unreachable | portals + (new) `dvh` bound |
| Sticky element detached | `top-*` matched to declared header height |

## The one architectural risk: collateral from restoring compilation

Restoring `src/components/site/` to the scanner re-enables **every** utility in
those 14 files, not only the nine measured as missing. Several already compile
from other files (so no change), but some may not, and those will alter rendering
beyond the four documented findings.

**Mitigation, and it is the most important verification step in the run:** after
the restore and *before* any deliberate edit, rebuild and diff all 80 baseline
screenshots. Anything that moves is attributable to the restore; anything that
moves later is attributable to an edit. Without that step, the two are
indistinguishable and a collateral regression could be shipped as part of a
"fix".

## Summary

| Property | Before | After |
|---|---|---|
| Breakpoints | 5 Tailwind defaults | identical |
| JS viewport detection | none (dead hook present) | none (dead hook removed) |
| Containment levels | 4, overlay unbounded vertically | 4, overlay bounded by `dvh` |
| Sticky offsets | header 36px vs `top-14` 56px (mismatch) | both 56px (consistent) |
| Units | px/rem/vw/vh | + `dvh` in one place |
| Portals for overlays | yes | yes |
| Source of truth | CSS only | CSS only |
