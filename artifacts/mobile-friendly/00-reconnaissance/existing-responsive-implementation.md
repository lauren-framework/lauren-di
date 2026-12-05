<!-- mf:status=DONE -->
# Existing responsive implementation

This document records how the application currently does responsive layout,
measured in a real browser at eight viewports, and then names the one defect
that vitiates part of the implementation.

## Viewport matrix used for every measurement

| Name | CSS px | Represents |
|---|---|---|
| `320x568` | 320 × 568 | smallest phone still in use (iPhone SE 1st gen) |
| `375x812` | 375 × 812 | iPhone X/11/12/13 mini class |
| `430x932` | 430 × 932 | iPhone 14/15 Pro Max class |
| `768x1024` | 768 × 1024 | iPad portrait — the `md` boundary |
| `1024x768` | 1024 × 768 | iPad landscape / small laptop — the `lg` boundary |
| `1280x800` | 1280 × 800 | laptop |
| `1440x900` | 1440 × 900 | desktop |
| `1920x1080` | 1920 × 1080 | large desktop |

Ten routes were probed at each width — home, `/docs`, `/docs/0.1.0`,
`/docs/0.1.0/getting-started`, `/docs/0.1.0/guides/scopes`,
`/docs/0.1.0/reference`, `/docs/0.1.0/changelog`, `/contact`, `/info`,
`/privacy-policy` (plus a `not-found` probe) — giving 80 probes in
`baseline-screenshots/probe-report.json`.

The viewport meta tag is correct on every route:
`width=device-width, initial-scale=1`.

## How responsiveness is expressed

Three mechanisms, in order of how much they matter:

1. **Tailwind breakpoint variants at call sites.** The only mechanism used
   for layout. 14 files carry `md:` or `lg:`; the docs reader is the most
   variant-dense (`docs/[version]/layout.tsx`, `site-header.tsx`,
   `docs-sidebar.tsx`). The vocabulary is the Tailwind 4 default
   (40rem/48rem/64rem/80rem/96rem); no custom breakpoints are declared.
2. **CSS containment as a safety net.** `globals.css` ends with
   `html, body { overflow-x: clip; }` and `p code, li code, td code,
   dd code { overflow-wrap: anywhere; }`. These were added deliberately to
   stop inline code from widening long-form pages.
3. **A `matchMedia` hook that nothing uses.** `src/hooks/use-mobile.ts`
   exports `useIsMobile()` with `MOBILE_BREAKPOINT = 768`, but
   `grep -rn useIsMobile src/` returns only the definition — there are **no
   importers**. Responsive branching is done entirely with `md:hidden` /
   `lg:hidden` CSS classes. The hook is dead code today; it is also the one
   source file that trips the `react-hooks/set-state-in-effect` lint rule.

There are no container queries, no `@media` written by hand, and no
JavaScript-measured layout. This is a good property and this run preserves it.

## Navigation behaviour, as measured

| Width | Primary nav | Hamburger | Docs sidebar | TOC |
|---|---|---|---|---|
| 320–767 | hidden (`md:flex`) | visible | drawer via "Browse documentation" | hidden |
| 768–1023 | visible | hidden (`md:hidden`) | drawer (`lg:hidden`) | hidden |
| ≥1024 | visible | hidden | fixed column | visible |

The hamburger and the "Browse documentation" trigger are both reachable at
every mobile width and both open. Their *contents* are governed by the defect
below.

## The two drawers

`mobile-nav.tsx` declares the primary drawer as `w-72 max-w-[85vw]` and the
docs drawer as `w-80 max-w-[90vw]`. Measured in the browser at 375 × 812:

- primary drawer width: **136.16 px** (declared intent: `w-72` = 288 px,
  capped by `max-w-[85vw]` = 318.75 px)
- drawer links: **103 × 24 px**
- docs drawer scroller: client height 756 px, scroll height 826 px

Both declarations are inert. This is the defect described below.

## The docs reader

The reader is the densest surface and the one that behaves best:

- **No horizontal overflow at any of the 80 probes.** `horizontalOverflow`
  is `false` for every route at every viewport, `scrollWidth === innerWidth`.
- Nested slugs work: `/docs/0.1.0/guides/scopes` renders at 320 px with no
  overflow.
- Block code scrolls inside its own container rather than widening the page —
  the `overflow-wrap: anywhere` + `overflow-x: clip` pair does its job.
- Long tables in the reference page wrap rather than overflow.
- Heading order is legal on every probed page (no `headingSkip` entries).

## Typography, as measured

Base `html`/`body` font size is `16px` at every viewport, so iOS does not
zoom on focus. Contact inputs also compute to `16px`.

The only text under 12 px in the entire baseline is inline `code` at
**11.9 px** (240 occurrences, from the `0.85em` inline-code rule on a 14 px
paragraph). That is intentional visual treatment for code within prose, not a
readability defect for body copy — it is recorded here so later phases do not
re-report it as a finding.

## Touch targets, as measured

The single largest accessibility problem is control sizing, and it is
systemic rather than per-screen. From 80 probes:

| Control | Measured | Occurrences | Owner |
|---|---|---|---|
| Hamburger | 36 × 36 | 80 | `Button size="icon"` (`size-9`) |
| Brand link | 112 × 32 | 80 | header link |
| Search trigger | 38 × 32 | 80 | `Button size="sm"` (`h-8`) |
| Theme toggle | 36 × 36 | 80 | `Button size="icon"` |
| Copy code block | 28 × 28 | 64 | `doc-copy-button` |
| More copy options | 35 × 32 | 20 | `doc-copy-button` |
| Footer links (Terms, Privacy, Info, Contact) | 16 px high | 32/32/27/26 | `site-footer` |
| Docs sidebar links | 240 × 36 | 20 | `docs-sidebar` |
| Version switcher | 232 × 38 | 20 | `version-switcher` |

Small-target counts range from 13 per page (`not-found` at desktop) to 153
(`/docs/0.1.0/reference` at 1440). The `Button` size scale is
`sm h-8` (32), `default h-9` (36), `lg h-10` (40), `icon size-9` (36) — every
size in the system is below the 44 × 44 CSS pixel guidance, which is why this
appears everywhere rather than in a few places.

## What is broken and what is merely small

These are different problems with different causes and must not be conflated:

**Merely small (design-system sizing, a real but incremental issue):** every
sub-44px control above. These render correctly and are usable; they are
smaller than the guidance.

**Broken (utilities that never reach the stylesheet):** a subset of layout
classes produce no CSS at all, so the elements they govern fall back to
browser defaults rather than to the declared design.

## The defect: `site/` in `.gitignore` silently deletes part of the stylesheet

### Evidence

The root `.gitignore` line 37 is `site/`, added for a legitimate reason: the
repository's `nox -s docs` session renders mkdocs output into `site/`, which
must not be committed. The pattern is unanchored, so it matches at any depth —
including `website/src/components/site/`.

Verified:

```
$ git check-ignore -v website/src/components/site/site-header.tsx
.gitignore:37:site/    website/src/components/site/site-header.tsx

$ git ls-tree -r --name-only HEAD | grep -c 'website/src/components/site/'
0
$ git ls-tree -r --name-only HEAD | grep -c 'website/src/'
50
```

Tailwind CSS 4 performs automatic source detection and **honours
`.gitignore`**. Because no `@source` directive overrides the detection
(`globals.css` has only `@import "tailwindcss"`), utilities that appear *only*
inside the ignored directory are never emitted.

Verified in the compiled stylesheet, both locally and from production
(`https://lauren-di.lauren-py.dev/_next/static/chunks/302df62twthr0.css`,
58,332 bytes, identical filename and size):

```
generated h-*      : h-10 h-2.5 h-4 h-8 h-9 h-auto h-full h-px      (no h-14)
generated w-*      : w-2.5 w-3/4 w-4 w-fit w-full                   (no w-72, no w-80)
generated size-*   : size-10 size-12 size-2 size-3.5 size-4 size-5 size-6 size-9 size-full  (no size-8)
generated max-h-*  : max-h-[300px] max-h-[calc(100vh-3.5rem)] max-h-screen ...   (no max-h-[400px])
generated max-w-*  : max-w-2xl max-w-3xl max-w-7xl max-w-md max-w-xl max-w-[calc(100%-2rem)]  (no max-w-[85vw])
```

The correlation is exact. Each missing utility is used **only** inside
`src/components/site/`:

| Missing utility | Sole user |
|---|---|
| `h-14` | `site/site-header.tsx` |
| `size-8` | `site/site-header.tsx` |
| `w-72`, `max-w-[85vw]` | `site/mobile-nav.tsx` |
| `w-80`, `max-w-[90vw]` | `site/mobile-nav.tsx` |
| `max-h-[400px]` | `site/doc-search-dialog.tsx` |
| `backdrop-blur`, `sm:text-5xl`, `md:py-28` | `site/`, `app/` |

Controls confirm the mechanism rather than coincidence: `max-w-7xl` *is*
generated, because it is also used in the tracked `src/app/page.tsx`. And
`sm:px-6` is absent even though `src/app/page.tsx` uses it, because that
utility happens to appear in the ignored set too — the union of uses decides,
and the ignored half wins the subtraction.

### Consequences measured in the browser

| Element | Declared | Measured | Cause |
|---|---|---|---|
| Header inner bar | `h-14` (56 px) | **36 px** | `.h-14` absent, content height wins |
| Mobile primary drawer | `w-72 max-w-[85vw]` | **136.16 px** | `.w-72` and `.max-w-[85vw]` absent |
| Search dialog | contained in viewport | **top −75, bottom 887, height 962 in an 812 px viewport** | `max-h-[400px]` absent from the list; dialog grows past the screen |
| Search input | visible on open | **top −74, off-screen** | consequence of the dialog height |

The search dialog is the worst of these: on a 375 × 812 phone the dialog is
962 px tall and positioned starting 75 px *above* the viewport, so the search
input is off-screen and the result list cannot be reached. Once the user
types, the layout reflows to `top: 45, bottom: 767` and becomes usable —
so the failure is specifically the *empty state*, which is the first thing a
user sees after tapping search.

### Why the existing gates did not catch it

`scripts/check-mobile.mjs` asserts viewport presence, absence of horizontal
overflow, and that the hamburger and "Browse documentation" drawers *open and
list pages*. It does not assert header height, drawer width, or that the
search dialog fits the viewport. No horizontal overflow occurs in any of the
broken states, because the failures are vertical and inwards. So a genuine,
user-visible breakage passes the project's own mobile gate.

### Why this matters twice

The same `.gitignore` rule is also a **repository-integrity defect**: none of
the 14 files in `website/src/components/site/` are in version control. A clean
clone has `website/src/app/` (24 files) but no `components/site/`, so the
imports in `site-header.tsx`'s consumers would fail to resolve. Netlify builds
from git, so the deployed artefact survives only because the files still exist
in this working tree. That is a latent, not a hypothetical, break: the next
`git clean -xdf`, a fresh clone, or a CI checkout loses the entire site shell.

Both consequences have a single cause and a single fix, which is why they are
recorded as one finding rather than two.

## Summary for later phases

- Responsive *strategy* is sound: CSS-only breakpoints, no JS layout, correct
  viewport meta, no horizontal overflow anywhere, legal heading order.
- Responsive *execution* is partial: a gitignore accident removes a specific,
  identifiable set of utilities, breaking the header height, both drawer
  widths and the search dialog's empty state — and simultaneously removing 14
  source files from version control.
- Touch-target sizing is uniformly below 44 px because the component layer's
  size scale is desktop-derived.
