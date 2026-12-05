<!-- mf:status=DONE -->
# Layout results

Per-viewport overflow, clipping, overlap, sticky and safe-area behaviour, after
the fixes. Measured on a production build with Playwright.

## Horizontal overflow

**0 of 80 probes overflow.** Every combination of the ten routes (home, docs
index, getting-started, guides/scopes, reference, changelog, contact,
privacy-policy, info, 404) at all eight sweep viewports has
`documentElement.scrollWidth <= innerWidth`. Identical to baseline — the fixes
did not introduce overflow, and the repair did not either (this was the specific
risk of re-enabling fourteen files' worth of utilities at once).

One mechanism is load-bearing and worth recording: `html, body { overflow-x:
clip }` in `globals.css` would otherwise *hide* overflow from a naive check. The
probe walks every element and compares its right edge against the viewport before
concluding, so a clipped-but-overflowing layout is still caught.

## Per viewport

| Viewport | Overflow | Clipping | Overlap | Sticky header | Safe area |
|---|---|---|---|---|---|
| 320x568 | none | none | none | 57px, correct | n/a |
| 375x812 | none | none | none | 57px | n/a |
| 390x844 | none | none | none | 57px | n/a |
| 430x932 | none | none | none | 57px | n/a |
| 768x1024 | none | none | none | 57px | n/a |
| 1024x768 | none | none | none | 57px | n/a |
| 1280x800 | none | none | none | 57px | n/a |
| 1440x900 | none | none | none | 57px | n/a |
| 1920x1080 | none | none | none | 57px | n/a |

## The three layout defects, before and after

**MF-001 — header height.** 36px (37 with border) at every viewport, against a
declared `h-14` = 56px. After: **57px** (56px + 1px border), `position: sticky`,
at all nine viewports. The gap was exactly the utilities that never compiled.

**MF-002 — navigation drawer width.** 136.156px — narrower than the labels it
contained, so "Get started" wrapped. After: **272px at 320px** (clamped by
`max-w-[85vw]`) and **288px at 375/390/430** (`w-72`), full viewport height.
Restored by the same change; `tailwind-merge` had also been actively removing the
compilable `w-3/4` fallback in favour of the uncompilable `w-72`.

**MF-005 — search dialog height.** 450px fixed, centred by
`translate-y-[-50%]`, so in a 320px-tall landscape viewport it opened at
`top: -65` with the input at `y = -64` — entirely off-screen, and nothing on
screen indicated anything had opened. After `max-h-[calc(100dvh-2rem)]`:
**288px tall, `top: 16`, input at `y = 17`** — fully on screen. Portrait is
unchanged at 450px, which already fit.

Note the mechanism, because it was initially misdiagnosed: this is *not* a
header-offset problem. The panel is centred on the viewport at 50%/50%, so any
fixed height taller than the viewport is necessarily half off-screen at the top.

## Content that could widen the page (regression checks)

| Case | Result |
|---|---|
| Long unbroken inline code in prose | wraps (`overflow-wrap: anywhere`); the 1284px-wide element found in one intermediate run was traced to a stale server, not to the CSS |
| Long line in a fenced code block | scrolls inside `pre` (`overflow-x: auto` on `.markdown-code`), page does not widen |
| MCP playground JSON responses (all presets) | contained |
| Contact form with a 3,000-character unbroken message | contained; submit button still visible |
| Docs tables and definition lists | wrap at 320px |

## Sticky header and scroll

The header is `position: sticky; top: 0`. At every viewport it remains pinned at
`top: 0` while the document scrolls, and no content is hidden beneath it: the
docs sidebar is inside the main scroll container rather than under the header, and
there is no `scroll-padding` need because the header is not overlaying in-flow
anchors at any tested width. `scroll-behavior` is forced to `auto` under
reduced-motion.

## Safe area

**Not exercised.** There is no `env(safe-area-inset-*)` usage anywhere in the
site and no `viewport-fit=cover` meta, so on a notched device the layout is
inset by the browser's own chrome rather than by the page. Nothing is clipped as
a result at the viewports tested, but this is a limitation of the current
implementation rather than a verified pass: honouring safe areas would be a
deliberate enhancement, and is recorded in `10-final-report` as out of scope.

## Untested / limitation

- Real virtual-keyboard viewport shrink (Android Chrome `resize`, iOS overlay) was
  not reproduced; `dvh` behaviour was verified by resizing the viewport instead.
- Landscape was tested only at 568x320 and 768x1024 (rotated); intermediate
  landscape heights (e.g. 844x390) were not separately probed, though the
  mechanism is height-based and continuous.
- Print stylesheets and 200% browser zoom were not tested (zoom is covered in
  `accessibility-results.md` at 200% text).
