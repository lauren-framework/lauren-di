<!-- mf:status=DONE -->
# Findings

Nine findings, derived from the Phase 0 baseline and the Phase 1 interrogation.
Every one is backed by a measured value, a source reference, or both. Three
observations from earlier phases were checked and **withdrawn**; they are listed
at the end so they are not reintroduced.

Severity: **P0** blocks a workflow or a build · **P1** significant harm ·
**P2** notable, non-blocking · **P3** minor.

---

## MF-001 — `site/` in `.gitignore` removes the site shell from version control

- Route: all routes (`/`, `/docs/*`, `/contact`, `/info`, legal pages)
- Component: repository configuration — `.gitignore:37` vs `website/src/components/site/`
- Viewport: all (320x568, 375x812, 430x932, 768x1024, 1024x768, 1280x800, 1440x900, 1920x1080)
- Category: layout
- Severity: P0
- Reproducibility: always
- Confidence: High

### Current behaviour

The repository root `.gitignore` line 37 is `site/`, added so that `nox -s docs`
output (mkdocs `site/`) stays untracked. The pattern is unanchored, so it also
matches `website/src/components/site/`. As a result **all 14 files of the site
shell are absent from version control**, while the other 50 files under
`website/src/` are tracked.

### Expected behaviour

A repository builds from a clean checkout. Every source file the application
imports is either tracked or generated at build time. `website/src/components/site/`
is hand-written source and must be tracked; only the mkdocs output directory
`site/` at the repository root should be ignored.

### Evidence

Source: `.gitignore:37` is `site/`; the surrounding comment says
"`nox -s docs` renders `docs/` + `mkdocs.yml` into `site/`".

```
$ git check-ignore -v website/src/components/site/site-header.tsx
.gitignore:37:site/    website/src/components/site/site-header.tsx

$ git ls-tree -r --name-only HEAD | grep -c 'website/src/components/site/'
0
$ git ls-tree -r --name-only HEAD | grep -c 'website/src/'
50
```

Repro: `git ls-files website/src/components/site/` returns nothing; `ls` on the
same directory lists 14 files. `netlify.toml` builds with `base = "website"` from
a git checkout, so a clean clone cannot build this application.

### User impact

Latent but severe. Nothing is broken *today* because the files still exist in the
working tree. The next `git clean -xdf`, fresh clone, CI checkout, or new
contributor loses the entire site shell — header, footer, both drawers, search
dialog, docs sidebar, contact form, and the MCP playground. The deployed site
survives only as long as this one working copy does. It also makes every future
change to those components invisible to `git diff` and untestable by CI.

This is the finding that must be fixed first: MF-002 cannot be fixed without it,
and no review of the site shell is currently possible.

---

## MF-002 — Tailwind never compiles utilities used only in the ignored directory

- Route: all routes
- Component: `src/components/site/*` via the Tailwind 4 content scanner
- Viewport: all 8
- Category: layout
- Severity: P0
- Reproducibility: always
- Confidence: High

### Current behaviour

Tailwind 4 discovers source files automatically and **honours `.gitignore`**.
`globals.css` contains only `@import "tailwindcss"` — there is no `@source`
directive — so any utility class appearing *only* inside
`website/src/components/site/` is treated as unused and never emitted into the
compiled stylesheet. The production stylesheet therefore lacks the classes that
define the shell's geometry.

### Expected behaviour

Every utility class used in the application's source is present in the compiled
stylesheet, so declared layout is the rendered layout.

### Evidence

Source: `website/src/app/globals.css:1` (`@import "tailwindcss";`) with no
`@source` list. Production stylesheet fetched from
`https://lauren-di.lauren-py.dev/_next/static/chunks/302df62twthr0.css`
(58,332 bytes; identical content hash to the local build).

Generated versus absent, in the **production** CSS:

| Family | Present | Absent |
|---|---|---|
| `h-*` | h-10, h-2.5, h-4, h-8, h-9, h-auto, h-full, h-px | **h-14** |
| `w-*` | w-2.5, w-3/4, w-4, w-fit, w-full | **w-72, w-80** |
| `size-*` | size-10, size-12, size-2, size-3.5, size-4, size-5, size-6, size-9, size-full | **size-8** |
| `max-h-*` | max-h-[300px], max-h-[calc(100vh-3.5rem)], max-h-screen | **max-h-[400px]** |
| `max-w-*` | max-w-2xl, max-w-3xl, max-w-7xl, max-w-md, max-w-xl, max-w-[calc(100%-2rem)] | **max-w-[85vw], max-w-[90vw]** |

The correlation is exact: each absent utility is used **only** inside the
ignored directory. Controls proving the mechanism: `max-w-7xl` *is* generated
because it is also used in the tracked `src/app/page.tsx`; `w-3/4` *is*
generated because the tracked `src/components/ui/sheet.tsx` uses it.

Repro: `grep -c '\.h-14' production.css` → 0 while
`grep -rn 'h-14' website/src/` → `site-header.tsx` only.

### User impact

Three visible symptoms, documented separately as MF-003, MF-004 and MF-005.
Collapsing them here: the header is 20px too short on every page, both
navigation drawers are less than half their intended width, and the search
overlay is 150px taller than the phone screen. Fixing this one cause resolves
all three.

---

## MF-003 — Header renders 36px instead of the declared 56px on every page

- Route: all 10 human-facing routes
- Component: `src/components/site/site-header.tsx` (inner bar `h-14`)
- Viewport: all 8 — measured at 320x568, 375x812, 430x932, 768x1024, 1024x768, 1280x800, 1440x900, 1920x1080
- Category: layout
- Severity: P0
- Reproducibility: always
- Confidence: High

### Current behaviour

The sticky header's inner bar declares `h-14` (56px). It measures **36px** (37px
with the bottom border) at every route and every one of the eight viewports,
because `.h-14` is not in the compiled stylesheet (MF-002). The bar sizes to its
content instead.

### Expected behaviour

A 56px bar, matching the declared `h-14`, and matching the `top-14` and
`max-h-[calc(100vh-3.5rem)]` offsets that the docs asides already use — those
utilities *do* compile and already assume 56px. The stylesheet's two halves
currently disagree.

### Evidence

Screenshot: `artifacts/mobile-friendly/00-reconnaissance/baseline-screenshots/`
contains all 10 routes at all 8 viewports, showing the cramped bar.

Measured in the browser (`geometry.mjs`, and `probe-sticky-header` in
`01-interrogation/probe-log.json`):

```
header     : h 37, top 0, position sticky
header > div : h 36, classes "mx-auto flex h-14 max-w-7xl items-center gap-2 px-4 sm:gap-4 sm:px-6"
computed     : .h-14 absent from stylesheet → falls back to content height
```

Source: `site-header.tsx` line with
`className="mx-auto flex h-14 max-w-7xl items-center gap-2 px-4 sm:gap-4 sm:px-6"`.

Repro: `node artifacts/mobile-friendly/geometry.mjs http://localhost:3320`
reports `headerInner.h = 36`.

### User impact

On desktop the header is visibly cramped: an 18px wordmark and a 32px logo in a
36px bar with no vertical breathing room. On mobile it costs less room but looks
compressed at 320px where the wordmark, hamburger, search and theme share the
band. The secondary effect is a 20px gap above the sticky docs asides
(`top-14` = 56px) on `lg`/`xl`.

Not the highest-harm symptom, but the most *visible* one, because it is on every
page at every width.

---

## MF-004 — Both navigation drawers render ~136px wide instead of 272–320px

- Route: all routes (the drawers are in the shared header)
- Component: `src/components/site/mobile-nav.tsx` (`w-72 max-w-[85vw]`, `w-80 max-w-[90vw]`)
- Viewport: 320x568, 375x812, 430x932 (primary drawer); 320–1023 (docs drawer)
- Category: navigation
- Severity: P0
- Reproducibility: always
- Confidence: High

### Current behaviour

The primary drawer declares `w-72 max-w-[85vw]` and the docs drawer
`w-80 max-w-[90vw]`. Measured on a 375×812 device after tapping the hamburger:

```
dialog : w 136.16  h 812   cssWidth "136.156px"  maxWidth "none"
  child: "flex flex-col gap-1.5 p-4"  w 135.16
    H2 : w 103.16  h 24
links  : 103 × 24 each (Docs, Get started, API, MCP)
```

The drawer sizes to its widest content.

Worse than a simple omission: `tailwind-merge` **removes the one width utility
that did compile**. `sheet.tsx` contributes `w-3/4` (present in the stylesheet),
but the caller's `w-72` is the same Tailwind group and wins the merge, then
fails to exist in CSS:

```
twMerge('inset-y-0 left-0 h-full w-3/4 border-r sm:max-w-sm',
        'w-72 max-w-[85vw] gap-0')
  -> 'inset-y-0 left-0 h-full border-r sm:max-w-sm w-72 max-w-[85vw] gap-0'
                              ^^^^^^ w-3/4 removed
```

So the element ends with **no width and no max-width in effect**, and the working
fallback is deleted.

### Expected behaviour

A 288px drawer on a 375px phone (or 272px at 320px via the `85vw` cap), with the
docs drawer at 320px. Both capped so they never exceed 85–90% of the viewport.

### Evidence

Screenshot: `01-interrogation/screenshots/01B-hamburger-drawer.png` and
`01C-docs-drawer.png` show the narrow drawer.

Measured (`probe-hamburger-drawer-box` in `01-interrogation/probe-log.json`):
`{"x":0,"y":0,"width":136.15625,"height":812}`.

Source: `mobile-nav.tsx` `<SheetContent side="left" className="w-72 max-w-[85vw] gap-0">`
and `<SheetContent side="left" className="w-80 max-w-[90vw] gap-0">`.

Repro: `node artifacts/mobile-friendly/interact.mjs` → `probe-hamburger-drawer-box`.

### User impact

A navigation drawer covering 36% of the screen instead of 77%, with four links
stacked in a 103px column at 24px each. The workflow completes — all four links
are reachable — but the drawer reads as broken, the link text truncates
("Get started" in a 103px column), and every link is a 24px tap target. On a
phone, where the drawer is the *only* route to primary navigation, this is the
most visible defect after the search overlay.

---

## MF-005 — The search dialog is taller than the screen; its input is off-screen

- Route: all routes (global overlay)
- Component: `src/components/site/doc-search-dialog.tsx` (`CommandList` `max-h-[400px]`)
- Viewport: 320x568, 375x812, 430x932, 768x1024, 1024x768
- Category: overlays
- Severity: P0
- Reproducibility: always
- Confidence: High

### Current behaviour

On 375×812, opening search produces a dialog 962px tall in an 812px viewport.
Radix centres it, so it renders from `y = −75` to `y = 887` and **the search
input sits entirely above the top edge**.

```
dialog: x16   y-75   w343  h962    maxHeight "none"
input : x53   y-74.5 w293  h48     ← wholly off-screen
list  :       y-26         h912    maxHeight "none"
viewport height: 812
```

The dialog becomes usable only after a query is typed, at which point it reflows
to `top 45 → bottom 767` with 11 results. A touch user has no way to type,
because the field is unreachable.

### Expected behaviour

The dialog and its result list stay within the viewport: `max-h-[400px]` on the
list bounds it, the dialog is centred, and the input is visible and focusable
immediately on open.

### Evidence

Screenshot: `01-interrogation/screenshots/01E-search-dialog.png` (empty, input
off-screen) and `01F-search-results.png` (after typing, usable).

Measured (`probe-search-dialog-geometry` in `01-interrogation/probe-log.json`):

```
dialog: {"x":16,"y":-75,"width":343,"height":962,"top":-75,"bottom":887}
input : {"x":53,"y":-74.5,"width":293,"height":48,"bottom":-26.5}
list  : {"x":17,"y":-26,"width":341,"height":912,"maxHeight":"none"}
viewportH: 812
```

Source: `doc-search-dialog.tsx` sets `max-h-[400px]`; that utility is absent from
the production stylesheet (MF-002). Independent of MF-004: this overlay is
`fixed`, not `inset-y-0`, and its failure is pure height, not offset.

Repro: `node artifacts/mobile-friendly/interact.mjs` → `probe-search-dialog-geometry`.

### User impact

The most-used secondary workflow on the site — search — **cannot be entered with
a finger** on any phone. A user taps the search control and gets a blank overlay
with nothing on screen to tap. The keyboard path is unaffected (focus moves into
the dialog and the browser scrolls), which is why this survived review: it only
harms touch users.

It is also an accessibility failure: the only interactive content is outside the
viewport, so a touch or switch user cannot reach it at all.

Note this is not an *unopenable* overlay — it opens, animates, and closes
correctly. It is correctly *positioned* for its height; the height is wrong.

---

## MF-006 — Every interactive control is below the 44×44 touch target

- Route: all routes
- Component: `src/components/ui/button.tsx` size scale, plus call-site sizing in `site-footer.tsx`, `mobile-nav.tsx`, `docs-sidebar.tsx`, `version-switcher.tsx`, `doc-copy-button.tsx`
- Viewport: all 8 (worst at touch widths 320–1024)
- Category: touch interaction
- Severity: P1
- Reproducibility: always
- Confidence: High

### Current behaviour

Measured sub-44px target counts per route at phone widths:

| Route | 320x568 | 375x812 | 430x932 | 1024x768 |
|---|---|---|---|---|
| docs-reference | 92 | 92 | 92 | 109 |
| docs-getting-started | 43 | 43 | 43 | 60 |
| docs-guides-scopes | 38 | 38 | 38 | 55 |
| docs-version | 32 | 32 | 32 | 49 |
| home | 30 | 30 | 29 | 30 |
| contact | 16 | 17 | 17 | 17 |

The specific offenders and their owners:

| Control | Measured | Owner |
|---|---|---|
| Copy code block | 28 × 28 | `doc-copy-button` (`size-8`, uncompiled) |
| Footer links | height 16px | `site-footer` |
| Drawer links | height 24px | `mobile-nav` |
| Version menu items | height 28px | `version-switcher` |
| Copy menu items | height 32px | `doc-copy-button` |
| Hamburger, theme toggle | 36 × 36 | `Button size="icon"` → `size-9` |
| Search trigger | 38 × 32 | `Button size="sm"` → `h-8` |
| Docs sidebar links | 240 × 36 | `docs-sidebar` |
| Hero CTAs | 125–154 × 40 | `app/page.tsx` |
| Version switcher | 232 × 38 | `version-switcher` |

The root cause is the component size scale: `sm` 32px, `default` 36px, `lg` 40px,
`icon` 36px. **No size in the system reaches 44px.**

### Expected behaviour

Interactive controls are at least 44 × 44 CSS px on touch devices, or meet
WCAG 2.5.8's 24px floor with adequate spacing where 44px is impractical for
inline text.

### Evidence

Screenshot: `00-reconnaissance/baseline-screenshots/*-375x812.png` across
routes; the footer and header are visibly small.

Measured: `probe-report.json` `smallTargets` arrays, aggregated above.

Source: `src/components/ui/button.tsx`:
```ts
default: "h-9 px-4 py-2 has-[>svg]:px-3",
sm:      "h-8 gap-1.5 rounded-md px-3 has-[>svg]:px-2.5",
lg:      "h-10 rounded-md px-6 has-[>svg]:px-4",
icon:    "size-9",
```

Constraint discovered by measurement: `tailwind-merge` will **not** let
`size-9` be overridden by `h-11 w-11` (both survive, outcome depends on
stylesheet order). It must be overridden with `className="size-11"`:
```
twMerge('size-9', 'h-11 w-11') -> 'size-9 h-11 w-11'   // NOT overridden
twMerge('size-9', 'size-11')   -> 'size-11'            // correct
```

Repro: `node artifacts/mobile-friendly/shoot.mjs` then inspect `smallTargets`.

### User impact

On a phone, the copy-code control is a 28×28 target — a 4.5mm square that a
fingertip misses routinely. Footer links at 16px high are effectively
un-tappable without care. The 768px touch device is worst served: it gets the
*desktop* layout (horizontal nav, no drawer) with 32px targets and no fallback
to larger ones.

This is a systemic design-system issue, not 20 separate mistakes. Fixing it at
the scale is one change; fixing it at call sites is 20 scattered overrides that
will drift.

---

## MF-007 — `prefers-reduced-motion` is never honoured

- Route: all routes
- Component: `src/components/ui/sheet.tsx`, `dialog.tsx`, and `src/app/globals.css`
- Viewport: all 8
- Category: accessibility
- Severity: P2
- Reproducibility: always
- Confidence: High

### Current behaviour

Every drawer and dialog animates in and out with slide, zoom and fade
transitions. A user who has requested reduced motion at the OS level still gets
all of them. There is no `motion-reduce:` variant anywhere in the source and no
`@media (prefers-reduced-motion: reduce)` rule in the stylesheet.

### Expected behaviour

When `prefers-reduced-motion: reduce` is set, animations are removed or reduced
to opacity changes, per WCAG 2.3.3 and standard platform practice.

### Evidence

Source: `grep -rn 'motion-reduce' website/src/` returns nothing;
`grep -c prefers-reduced-motion production.css` → **0**.

The animations themselves are present and working:
`grep -c slide-in-from-left production.css` → 1, likewise `zoom-in-95` and
`fade-in-0` (they compile because the tracked `ui/sheet.tsx` and `ui/dialog.tsx`
use them).

### User impact

Users with vestibular disorders, migraine sensitivity, or an OS-level motion
preference get slide and zoom transitions on every navigation drawer and every
dialog open. Nothing *depends* on the motion to convey state, so the harm is
discomfort rather than lost information — which is why this is P2 and not
higher, and also why the fix is cheap and low-risk.

---

## MF-008 — The header's active-page state is colour-only and not exposed to assistive technology

- Route: all routes with the header nav visible (≥768px)
- Component: `src/components/site/site-header.tsx`
- Viewport: 768x1024, 1024x768, 1280x800, 1440x900, 1920x1080
- Category: accessibility
- Severity: P2
- Reproducibility: always
- Confidence: High

### Current behaviour

The primary nav marks the active link only by swapping `text-foreground` for
`text-muted-foreground`. No `aria-current` is set, so assistive technology cannot
determine which section is active, and sighted users get colour-only
differentiation (WCAG 1.4.1).

### Expected behaviour

The active header link carries `aria-current="page"`, and the visual
distinction does not rely on colour alone. The codebase already has the correct
pattern one file away.

### Evidence

Source: `grep -rn 'aria-current' website/src/` returns exactly one hit —
`src/components/site/docs-sidebar.tsx:57: aria-current={active ? "page" : undefined}`.

Rendered DOM at 1440×900 on `/docs/0.1.0/getting-started`:
```
Docs         aria-current: null
Get started  aria-current: null
API          aria-current: null
MCP          aria-current: null
```

Contrast note: the difference between `text-foreground` and
`text-muted-foreground` in the light scheme is `oklch(0.145)` vs `oklch(0.556)`,
which is perceivable but is the only signal.

### User impact

A screen-reader user navigating the header cannot tell which section they are
in — the nav reads as four equivalent links regardless of location. A sighted
user with low colour perception may not notice the active state at all. Cheap to
fix, and the correct implementation already exists in `docs-sidebar.tsx`.

---

## MF-009 — `npm run lint` lints `.netlify/` build output (5,644 problems)

- Route: n/a (developer tooling)
- Component: `website/eslint.config.*` / `package.json` `lint` script
- Viewport: n/a
- Category: browser compatibility
- Severity: P2
- Reproducibility: always
- Confidence: High

### Current behaviour

`npm run lint` (`eslint .`) reports **5,644 problems (322 errors, 5,322
warnings)**, almost all originating from `.netlify/functions-internal/...`, the
Netlify Next.js runtime's generated serverless bundle. Linting only the source
directories gives the meaningful figure:

```
$ npx eslint src scripts
✖ 6 problems (3 errors, 3 warnings)
```

### Expected behaviour

`npm run lint` lints source only. Build output (`.next/`, `.netlify/`,
`node_modules/`) is ignored, and the command is usable as a pass/fail gate.

### Evidence

```
$ cd website && npm run lint
✖ 5644 problems (322 errors, 5322 warnings)

$ cd website && npx eslint src scripts
✖ 6 problems (3 errors, 3 warnings)
  src/hooks/use-mobile.ts:14            error  react-hooks/set-state-in-effect
  src/components/site/mobile-nav.tsx:81 error  react-hooks/set-state-in-effect
  (one further source error)
  src/components/site/site-footer.tsx   warning  unused eslint-disable directive
  src/components/site/site-header.tsx   warning  unused eslint-disable directive
```

Source: `package.json` `"lint": "eslint ."`.

### User impact

The project's lint command is not usable as a gate — it cannot distinguish a
real new error from 5,000 pre-existing ones in generated code. A contributor who
runs it learns nothing, and CI cannot enforce it. Separately, the 3 real source
errors are pre-existing and unaddressed, and the 2 unused-disable warnings live
in files that are currently untracked (MF-001), which is why nobody sees them.

---

## Withdrawn observations

Recorded so later phases do not resurrect them.

**W-1 — "Contact submit button is unreachable when the keyboard is open."**
Probe 14 reported `submitVisible: false` at a 476px visual viewport. That
probe measured at `scrollY: 0` and never attempted to scroll. Re-derived in
`keyboard.mjs`: the document is 730px at a 476px viewport, giving 254px of
scroll, and scrolling to the maximum puts the submit button at 217–253 —
fully in view, 223px clear. **Not a defect.**

**W-2 — "Missing utilities also break the drawer slide animation."**
Checked: `slide-in-from-left` (1), `slide-in-from-right` (1), `zoom-in-95` (1)
and `fade-in-0` (1) are all present in the production stylesheet, because the
tracked `ui/sheet.tsx` and `ui/dialog.tsx` use them. Animations are intact.
**Not a defect.**

**W-3 — "The search dialog's off-screen position is caused by a header-offset
mismatch."** The dialog is a fixed, vertically-centred overlay of height 962px in
an 812px viewport, so centring alone gives `top = (812 − 962) / 2 = −75`. The
drawer, by contrast, is `inset-y-0` and unaffected by header offset. The cause is
purely height (MF-005), not offset. **Explanation corrected; the finding stands.**
