<!-- mf:status=DONE -->
# Test summary

Phase 9 verification of the fixes recorded in `08-implementation/implementation-log.md`.
Everything below was run against a **production build** (`npm run build`, then
`node .next/standalone/server.js`), not `next dev`, so no result depends on
development-mode behaviour.

## Viewport matrix

Nine viewports, grouped into the three device classes the screenshots use. All
nine are covered; none is skipped.

| Viewport | Class | Overflow | Layout | Touch targets | Notes |
|---|---|---|---|---|---|
| 320x568 | mobile | pass (0 overflow) | pass | pass (inline links exempt) | Narrowest supported phone; drawer clamps to 272px via `max-w-[85vw]` |
| 375x812 | mobile | pass | pass | pass | iPhone reference height; basis for the search-dialog portrait check |
| 390x844 | mobile | pass | pass | pass | Added in Phase 9 to close a gap: the probe set used 375 and 430, and 390 is the most common modern iPhone width |
| 430x932 | mobile | pass | pass | pass | Largest phone class |
| 768x1024 | tablet | pass | pass | pass | Breakpoint boundary: the header hamburger is `md:hidden`, so the desktop nav appears here and the drawer is gone by design |
| 1024x768 | tablet | pass | pass | pass | Touch tablet: `pointer: coarse` gives 44px targets; sidebar 44px |
| 1280x800 | desktop | pass | pass | n/a (pointer) | Mouse: `pointer: fine`, sidebar back to its original 32px rows |
| 1440x900 | desktop | pass | pass | n/a (pointer) | |
| 1920x1080 | desktop | pass | pass | n/a (pointer) | |

Plus one out-of-matrix viewport used only for the search dialog: **568x320**
(phone in landscape). It is the only place the dialog's fixed height can exceed
the viewport, so it is where MF-005 is reachable.

## Pass/fail

| Suite | Result |
|---|---|
| `npx tsc --noEmit` | pass |
| `npx eslint src scripts` | pass, 0 errors, 0 warnings |
| `npm run lint` | pass (was 5,638 problems) |
| `nox -s website` | pass: tsc, build, `check:mobile`, `check:seo` (22 pages) |
| `check-mobile.mjs` — overflow, nav reachable, version tag, copy control | pass |
| `check-mobile.mjs` — new geometry/scroll/motion/comment assertions | pass, and each proved to fail on the defect |
| 80-probe sweep (8 viewports x 10 routes) | pass: 0/80 horizontal overflow |
| `pytest tests/unit/test_gitignore_contract.py` | 57 passed |
| Before/after screenshot pairs | 41 pairs, 41 differ, 0 identical |

The eight non-200 responses in the sweep are the deliberate 404 probes
(`/this-route-does-not-exist`), unchanged from baseline.

## How the before/after evidence was produced

The two builds differ in **one file**, `src/app/globals.css`:

- `before`: `@source not "../components/site"` (so the shell's utilities do not
  compile) and no reduced-motion block.
- `after`: `@source "../components/site"` and the reduced-motion block.

No component differs between them. Both were served simultaneously on separate
ports and captured with the same script, same routes, same viewports, so any
pixel difference is attributable to the fix rather than to timing or to a
different code path. An earlier attempt compared the fixed build against itself
and produced 41 identical pairs; that was discarded rather than reported.

## Limitations

- **Screenshots are viewport-sized, not full-page.** The drawer and dialog are
  fixed-position overlays, and a full-page capture of a page taller than the
  viewport makes the header/drawer ratio impossible to read. The four captured
  routes cover the shell, a dense docs page, the widest docs page and a form.
- **No real iOS or Android device was used.** Touch is emulated through
  Playwright's `hasTouch`/`isMobile` and the `pointer: coarse` media feature is
  driven by `hasTouch`. Behaviour that depends on a real virtual keyboard, real
  `dvh` changes on URL-bar collapse, or a real 120Hz scroll was not observed —
  see `layout-results.md` for the specific untested cases.
- **The legal pages remain drafts**, so `check:seo` emits its expected warning.
  That is a content decision, not a defect.
- **`prefers-reduced-motion` was verified by emulation** (`reducedMotion:
  "reduce"` in the browser context), not by changing an OS setting on a device.
