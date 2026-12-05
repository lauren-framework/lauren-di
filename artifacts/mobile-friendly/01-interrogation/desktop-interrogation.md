<!-- mf:status=DONE -->
# Desktop interrogation

Viewports in this document: **1280x800**, **1440x900**, **1920x1080**. The
touch-capable mid-range widths **768x1024** and **1024x768** are covered in
`tablet-interrogation.md`, and the phone widths **320x568**, **375x812** and
**430x932** in `mobile-interrogation.md`.

The desktop experience is good. This document therefore spends most of its
length establishing *what must not regress*, because that is the constraint the
mobile work is judged against.

## Layout at the three desktop widths

| Property | 1280x800 | 1440x900 | 1920x1080 |
|---|---|---|---|
| Content column | `max-w-7xl` = 1280px | capped at 1280px | capped at 1280px |
| Effective gutters | ~0px | 80px each side | 320px each side |
| Docs columns | sidebar + prose + TOC | same | same |
| Header height (measured) | 36px | 36px | 36px |
| Horizontal overflow | none | none | none |
| Sub-44px targets (docs/reference) | 153 | 153 | 153 |

At 1440 and 1920 the layout is *identical* except for surrounding whitespace,
because `max-w-7xl` caps the content at 1280px. This means desktop judgement
can be made once at 1280 and only spot-checked at the larger two widths — which
is what was done.

Breakpoint chain at desktop: `md:` (48rem/768px) enables the horizontal nav,
`lg:` (64rem/1024px) enables the docs sidebar, `xl:` (80rem/1280px) enables the
in-page TOC. So 1280x800 is the first width showing the **full three-column
reader**, and it is the most content-dense desktop state.

## What is correct at desktop

1. **The docs reader.** Three columns: a sticky sidebar tree, a prose column,
   a sticky TOC. Both asides use `sticky top-14 max-h-[calc(100vh-3.5rem)]`,
   and both of those utilities *are* generated, so the asides behave as
   designed. They stick 20px below the header rather than flush to it, because
   the header is 36px instead of 56px — a cosmetic 20px gap, not a break.
2. **Prose rendering.** `p` at 14px, `li` at 16px, `h1` at 30px, `code` at
   12px, `pre` at 13px. Code blocks scroll horizontally inside their own
   container; inline code wraps via `overflow-wrap: anywhere`. No page-level
   horizontal overflow at any width.
3. **Tables.** `/docs/0.1.0/reference` renders wide tables that wrap rather
   than overflow. `td` at 14px. This is the densest page (153 small targets)
   and it never widens the page.
4. **The MCP playground.** Two-column at `md:` and above. A long JSON response
   scrolls inside its box; the page does not grow. Verified by driving every
   preset.
5. **In-page anchors.** `scroll-mt-24` (96px) on headings is generous for a
   56px header, so anchor landings clear the header comfortably.
6. **Focus styling.** A consistent 3px `focus-visible` ring on every
   interactive primitive.
7. **Hover states** are used (`hover:bg-accent`) but never carry information
   alone — every hovered control is also focusable and labelled.

## What is wrong at desktop

Only two things, and both are the same root cause as the mobile findings:

**D1 — Header is 36px at every desktop width.** `h-14` never compiled, so
`<header>` measures 36–37px rather than 56px on `/`, `/docs/*`, `/contact`,
`/info`, and the legal pages alike. Visually the header is cramped: the wordmark
`text-lg` and the `size-8` logo leave no vertical breathing room. The logo is
also missing `size-8`, so it renders at its intrinsic 32×32 attribute size
rather than through the utility — which happens to match, masking the defect
here but not elsewhere.

**D2 — Dock/desktop control sizes are below 44px.** The desktop pointer target
guidance is looser than touch, but the same `Button` scale (32/36/40px) is used,
and the copy-code control is 28×28. On desktop this is a minor ergonomic issue;
it becomes a real one the moment a touch laptop or a tablet in landscape
(**1024x768**) is used.

## Desktop interaction checks

| Check | 1280x800 | 1440x900 | 1920x1080 |
|---|---|---|---|
| ⌘K / Ctrl+K opens search | OK | OK | OK |
| Search dialog fits viewport | **partially** — dialog is taller than needed, `max-h-[400px]` absent | same | same |
| Dropdowns stay inside viewport | OK | OK | OK |
| Keyboard tab order reaches all controls | OK | OK | OK |
| Sidebar sticky while scrolling | OK (20px gap) | OK | OK |
| TOC anchors land correctly | OK | OK | OK |
| Theme toggle persists | OK | OK | OK |
| Copy-code menu positioned sensibly | OK | OK | OK |

The search dialog is the one desktop defect: with `max-h-[400px]` missing the
result list expands to content height, so on a 900px-tall window the empty-state
dialog is needlessly tall and can exceed the viewport when a query returns many
results. It does not break at 1920x1080 (1080px available) but it does at
**1280x800** when results are numerous.

## Desktop regression contract

Any change made for mobile must leave the following unchanged at **1280x800**,
**1440x900** and **1920x1080**:

- `max-w-7xl` content cap (1280px) and the resulting centred column.
- The three-column docs reader at `xl` and above, including both sticky asides.
- `lg:` sidebar visibility and `md:` horizontal nav.
- Body/heading/code type sizes as measured above.
- No new horizontal scrollbar at any width.
- Table wrapping in `/docs/0.1.0/reference`.
- Playground JSON containment.
- The light and dark OKLCH token values (no colour drift).

The **only** intended desktop change is the header becoming 56px (D1), and the
secondary consequence that the sticky asides then sit flush under it. That is
the fix restoring the design that was already declared, not a redesign.
