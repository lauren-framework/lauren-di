<!-- mf:status=DONE -->
# Baseline test results

Captured 2025-12-05 at commit `08bcabe`, branch `chore/production-hardening`.
Every result below was produced by running the command shown; none is inferred.

## Environment

| Item | Value |
|---|---|
| Node | v22 (`NODE_VERSION = "22"`) |
| Package manager | npm/npx locally; bun in the Netlify build |
| Server used for probes | `.next/standalone/server.js`, `PORT=3320` |
| Browser | Playwright Chromium, `playwright@^1.50.0` |
| App commit | `08bcabe` (85 files, 7691 insertions) |

## 1. Typecheck — PASS

```
$ cd website && npx tsc --noEmit
$ echo $?
0
```

No errors, no warnings. The TypeScript baseline is clean, so any later type
error is attributable to a change made during this run.

## 2. Lint — pre-existing failures, not caused by this run

Running the project's own lint command lints the build output as well as the
source:

```
$ cd website && npm run lint        # eslint .
✖ 5644 problems (322 errors, 5322 warnings)
```

Almost every one of those comes from `.netlify/functions-internal/...` — the
Netlify Next.js runtime's generated function bundle, which `eslint .` picks up
because it is not excluded. That is a defect in the lint configuration, and it
is recorded here as a **baseline condition**: the project's lint command is not
usable as a gate today.

Linting only the source gives the meaningful number:

```
$ cd website && npx eslint src scripts
✖ 6 problems (3 errors, 3 warnings)

src/hooks/use-mobile.ts:14   error  react-hooks/set-state-in-effect
src/components/site/mobile-nav.tsx:81   error  react-hooks/set-state-in-effect
(src)   error  react-hooks/set-state-in-effect
src/components/site/site-footer.tsx   warning  unused eslint-disable directive
src/components/site/site-header.tsx   warning  unused eslint-disable directive
```

Three real source errors exist at baseline. All three are
`react-hooks/set-state-in-effect`, i.e. calling a state setter synchronously in
an effect body:

- `use-mobile.ts:14` — `setIsMobile(window.innerWidth < MOBILE_BREAKPOINT)`
  inside the mount effect. Note this hook has **no importers** (see
  `existing-responsive-implementation.md`).
- `mobile-nav.tsx:81` — `useEffect(() => setOpen(false), [pathname])`.

These are baseline smells, not regressions. They are relevant because the two
drawers are in scope for this run: a fix that closes the drawer on navigation
must not add a fourth instance of this pattern.

`npm run lint` remains red at baseline and is **not** used as a pass/fail gate
for this run; `npx eslint src scripts` is the meaningful signal and its three
errors are recorded as pre-existing.

## 3. Aggregate project gate — PASS

```
$ cd website && PORT=3320 uv run nox -s website --no-venv -- --skip-browser
```

Completed in ~30 s. This session stages `docs/` and `CHANGELOG.md` into
`website/repo-docs/`, runs `tsc`, `next build`, and the mobile and SEO scripts.
It passed at baseline, which is itself the important finding: **the project's
mobile gate passes on a build where the search dialog is unusable and both
drawers are a quarter of their intended width.** The gate's assertions are
listed in `existing-responsive-implementation.md` §"Why the existing gates did
not catch it"; they cover horizontal overflow and drawer *openability*, not
containment or dimensions.

## 4. Build and serve — PASS

```
$ cd website && npm run build        # next build + copy static into standalone
$ PORT=3320 node .next/standalone/server.js
```

`/` and `/docs/0.1.0/guides/scopes` both returned **200**. The standalone
server is the same server Netlify runs, so probes against `:3320` exercise
production behaviour rather than dev-mode behaviour.

## 5. Structured browser probes — 80 probes, 4 defects

```
$ node artifacts/mobile-friendly/shoot.mjs http://localhost:3320
```

80 page probes (10 routes × 8 viewports, listed in
`existing-responsive-implementation.md`). Results:

| Assertion | Result |
|---|---|
| Viewport meta present and correct | PASS — `width=device-width, initial-scale=1` everywhere |
| Horizontal overflow | **PASS** — `horizontalOverflow: false` on all 80 |
| Heading order legal | **PASS** — no heading skips on any probe |
| Body text ≥ 12 px | **PASS** — only inline `code` at 11.9 px (intentional) |
| Touch targets ≥ 44 × 44 | **FAIL** — 13 to 153 sub-44px targets per page |
| Header height as declared (56 px) | **FAIL** — measures 36/37 px |
| Drawer width as declared (288 px) | **FAIL** — measures 136.16 px |
| Search dialog fits viewport | **FAIL** — 962 px tall in an 812 px viewport, input off-screen |

Full data: `baseline-screenshots/probe-report.json`. Screenshots: 80 PNGs in
`baseline-screenshots/`.

## 6. Interaction probes — 20 probes

```
$ node artifacts/mobile-friendly/interact.mjs http://localhost:3320
```

Real taps, swipes and keyboard input (not synthetic events), recorded in
`01-interrogation/screenshots/probe-log.json`. Findings that matter:

| Probe | Result |
|---|---|
| Hamburger opens drawer | PASS |
| Drawer width | 136.16 px (declared 288 px) |
| Drawer link height | 24 px |
| Docs drawer opens, lists pages | PASS |
| Docs drawer scroll | client 756 / scroll 826 — scrolls |
| Search opens | PASS |
| **Search dialog geometry** | `top: -75, bottom: 887, height: 962`, `maxHeight: "none"` |
| **Search input on open** | `top: -74` — **off-screen** |
| Search after typing | reflows to `top: 45, bottom: 767`, 11 results, usable |
| Copy-code menu | opens at `left: 0`, width 175 px, items 32 px high |
| Version menu | 264 × 136, items 28 px high |
| Virtual keyboard (contact) | field visible, submit `top: 471, bottom: 507` at `vh: 476` |
| Console | `ERR_TOO_MANY_REDIRECTS` on one resource; failed `_rsc` requests |

### Correction: the contact-form keyboard finding was a false positive

The interaction probe reported `submitVisible: false` with a 476 px visual
viewport, which looked like a "cannot submit the form on a phone" defect. It
is not. That probe measured at `scrollY = 0` and did not attempt to scroll.

A follow-up probe (`artifacts/mobile-friendly/keyboard.mjs`) shrank the
viewport to 476 px and measured at four scroll positions:

```
at-812:                submit 471–507, maxScroll 1,   submitInView true
at-476-unscrolled:     submit 471–507, maxScroll 254, submitInView false
at-476-focused-message:submit 471–507, maxScroll 254, submitInView false
at-476-scrolled-max:   submit 217–253, maxScroll 254, submitInView true
at-476-scrollIntoView: submit 220–256,              inView true
```

The document is 730 px tall at a 476 px viewport, so 254 px of scrolling is
available, and scrolling to the maximum brings the submit button fully into
view with 223 px to spare. Tapping the message field does not itself scroll
(the browser leaves it, since the field is already visible), but a user
reaches the button with an ordinary swipe. **This is normal behaviour for a
form taller than the keyboard-reduced viewport, not a defect.** Recorded here
so later phases do not build a fix for a problem that does not exist.

The one genuine observation kept from this probe: at a 812 px viewport the
contact page has only `maxScroll: 1`, so the form sits right at the fold —
cosmetic, not functional.

## 7. CSS compilation audit — THE ROOT CAUSE

```
$ curl -s https://lauren-di.lauren-py.dev/_next/static/chunks/302df62twthr0.css -o prod.css
$ ls -l prod.css
58332 bytes
```

The production stylesheet is byte-identical in size to the locally built one
and has the same content-hash filename. Utility enumeration on the
**production** file:

| Family | Generated | Notably absent |
|---|---|---|
| `h-*` | h-10, h-2.5, h-4, h-8, h-9, h-auto, h-full, h-px | **h-14** |
| `w-*` | w-2.5, w-3/4, w-4, w-fit, w-full | **w-72, w-80** |
| `size-*` | size-10, size-12, size-2, size-3.5, size-4, size-5, size-6, size-9, size-full | **size-8** |
| `max-h-*` | max-h-[300px], max-h-[calc(100vh-3.5rem)], max-h-screen, max-h-(--radix-…) | **max-h-[400px]** |
| `max-w-*` | max-w-2xl, max-w-3xl, max-w-7xl, max-w-md, max-w-xl, max-w-[calc(100%-2rem)] | **max-w-[85vw], max-w-[90vw]** |
| `sm:` variants | 18 rules total | most `sm:` utilities |

Root cause, verified with `git check-ignore`:

```
$ git check-ignore -v website/src/components/site/site-header.tsx
.gitignore:37:site/    website/src/components/site/site-header.tsx
```

The root `.gitignore` pattern `site/` (line 37), intended for mkdocs output
from `nox -s docs`, also matches `website/src/components/site/`. Tailwind 4's
automatic source detection honours `.gitignore` and there is no `@source`
directive in `globals.css`, so classes used only in that directory are never
emitted. See `existing-responsive-implementation.md` for the full correlation
table.

## 8. Repository integrity — 14 source files untracked

```
$ git ls-tree -r --name-only HEAD | grep -c 'website/src/components/site/'
0
$ git ls-tree -r --name-only HEAD | grep -c 'website/src/'
50
```

All 14 files in `website/src/components/site/` are absent from `HEAD`. Netlify
builds from git (`netlify.toml`, `base = "website"`), so a fresh clone cannot
build this application. Recorded as a P0 repository-integrity finding with the
same root cause as the CSS defect.

## 9. Project test suite — unaffected baseline

```
$ uv run pytest tests/unit/test_gitignore_contract.py -q
55 passed in 0.98s
```

The project's gitignore contract test passes, because it asserts what must be
*ignored* (`site/index.html` etc.) and does not assert that no tracked source
lives under a directory matching an ignore pattern. This is why the defect
survived: the one test that could plausibly have caught it checks only one
direction.

## Summary of baseline failures

| # | Failure | Severity | Cause |
|---|---|---|---|
| B1 | `site/` gitignore hides 14 site components from git | **P0** | `.gitignore:37` unanchored pattern |
| B2 | Missing utilities break header height, drawer widths, search dialog | **P0** | same pattern + Tailwind 4 gitignore-aware scan |
| B3 | Search dialog 962 px tall, input off-screen on open | **P0** | consequence of B2 |
| B4 | Drawer link height 24 px | **P1** | call-site sizing |
| B5 | All controls below 44 × 44 | **P1** | desktop-derived `Button` size scale |
| B6 | Footer links 16 px high, sidebar links 36 px | **P1** | call-site sizing |
| B7 | 3 × `react-hooks/set-state-in-effect` errors | P2 | pre-existing |
| B8 | `npm run lint` lints `.netlify/` (5644 problems) | P2 | eslint ignores not configured |
| B9 | `useIsMobile` hook has no importers | P3 | dead code |

B1–B3 share one root cause and must be fixed together. B4–B6 are the touch
sizing work. B7–B9 are recorded so later phases do not mistake them for
regressions introduced by this run.

Rejected in this phase (see above): the contact-form keyboard finding was a
measurement artefact, not a defect.

## Reproducibility

Every artefact in this document can be regenerated:

```bash
node artifacts/mobile-friendly/shoot.mjs    http://localhost:3320
node artifacts/mobile-friendly/interact.mjs http://localhost:3320
node artifacts/mobile-friendly/geometry.mjs http://localhost:3320
```
