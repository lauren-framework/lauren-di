<!-- mf:status=DONE -->
# Mobile-friendly implementation report

A mobile-friendliness pass over the `lauren-di` documentation site in `website/`
(Next.js 16, Tailwind 4, shadcn/ui). Every claim below was verified against a
**production build** with measured values; nothing is asserted from reading
class names.

## Executive summary

The site had **five P0 defects, four P1/P2 defects, and they reduced to one
root cause**: an unanchored `site/` pattern on line 37 of the root `.gitignore`.

That line was written to keep the mkdocs output untracked. Unanchored, it also
matched `website/src/components/site/`, and that had two independent
consequences:

1. All **fourteen** files of the site shell were absent from version control — a
   clean clone could not build the application at all.
2. Tailwind 4's scanner honours `.gitignore`, so none of those fourteen files
   contributed any utility class to the compiled CSS.

Consequence 2 is what users saw: a header half its intended height, navigation
drawers narrower than their own labels, a search dialog that opened entirely
off-screen in landscape, and — because the components were also where the
responsive work would have lived — no touch-target floors and no reduced-motion
support.

The fix was `site/` → `/site/`, plus `@source "../components/site"` in
`globals.css` so the compiled CSS no longer depends on version-control state, and
then the responsive work the shell had been unable to express. **All nine
findings are closed.** Touch-target violations across touch viewports fell from
1,274 to 234, and every remaining one is an inline prose link that WCAG 2.5.8
explicitly exempts. Desktop is unchanged to the element: the new floors are
behind `pointer-coarse:`, so a mouse user sees the same 1,972 sub-44px targets as
before.

## Initial application assessment

- **Routes inspected:** 10 — `/`, `/docs`, `/docs/0.1.0/getting-started`,
  `/docs/0.1.0/guides/scopes`, `/docs/0.1.0/reference`, `/changelog`,
  `/contact`, `/privacy-policy`, `/terms-of-service`, `/info`, plus a 404.
- **Components inspected:** 39 — 13 `ui/` primitives, 14 `site/` shell
  components, 5 docs components, 4 page-level compositions, plus `markdown.tsx`
  and the MCP playground.
- **Workflows tested:** 7 — open/close the navigation drawer, open the docs
  drawer, search the documentation, toggle and persist the theme, copy a code
  block, submit the contact form, and traverse the header by keyboard.
- **Viewports tested:** 9 — 320x568, 375x812, 390x844, 430x932, 768x1024,
  1024x768, 1280x800, 1440x900, 1920x1080, plus 568x320 landscape for the search
  dialog.
- **Initial mobile readiness:** **not usable.** The header was 36px so it could
  not hold its controls, both drawers were 136px wide so their labels wrapped,
  the search input was off-screen in landscape, and no control met a 44px touch
  target. Separately, and more seriously, the application could not be built from
  a clean checkout.

## Findings summary

| Severity | Count | Resolved | Deferred |
| - | - | - | - |
| P0 | 5 | 5 | 0 |
| P1 | 1 | 1 | 0 |
| P2 | 3 | 3 | 0 |
| P3 | 0 | 0 | 0 |

P0: the untracked shell (MF-001), the skipped utilities (MF-002), the 36px
header (MF-003), the 136px drawers (MF-004), the off-screen search dialog
(MF-005). P1: touch targets (MF-006). P2: reduced motion (MF-007), colour-only
active state (MF-008), lint noise (MF-009).

Three observations raised earlier in the run were **withdrawn** after
re-measurement rather than reported as findings; they are listed at the end of
`02-findings/findings.md`.

## Implementation summary

- **Modified files:** 15 — `.gitignore`, `AGENTS.md` (test count),
  `CHANGELOG.md`, `noxfile.py` (`RUFF_TARGETS`), `website/.gitignore`,
  `tests/unit/test_gitignore_contract.py`,
  `website/{next.config.ts,eslint.config.mjs,scripts/check-mobile.mjs}`,
  `website/src/app/globals.css`, `website/src/app/og.png/route.tsx`,
  `website/src/components/markdown.tsx`, `website/src/components/ui/{button,input,dropdown-menu}.tsx`,
  `website/src/site.config.ts`, and seven of the fourteen shell components.
  One file deleted: `website/src/hooks/use-mobile.ts` (no importers).
- **New / updated components:** none new. Seven shell components updated
  (`site-header`, `mobile-nav`, `docs-sidebar`, `version-switcher`,
  `site-footer`, `doc-search-dialog`, `contact-form`) and two shared primitives
  (`button`, `input`) plus `dropdown-menu`, so the touch floors apply everywhere
  the primitive is used rather than at each call site.
- **New dependencies:** **none.** Every fix uses what the stack already had:
  Tailwind's `pointer-coarse:` media variant, `dvh` units, one CSS media query,
  and React's documented render-time state adjustment in place of two effects.
- **Navigation and responsive architecture changes:** the touch-vs-mouse split
  moved into the design system. Targets are enlarged with `pointer-coarse:`
  rather than unconditionally, which is why desktop geometry is provably
  unchanged. The drawer's close-on-navigate logic moved from `useEffect` to a
  render-time state adjustment, which fixes both the lint error and the
  after-paint flash. The search dialog gained a `dvh` cap and a `min-h-0 flex-1`
  list so it fits any viewport height rather than any viewport wider than 400px.
- **Accessibility improvements:** `aria-current="page"` on the active section
  (colour was the only signal before); a global `prefers-reduced-motion` block,
  which the built CSS did not contain at all; touch targets at or above 44px for
  every non-inline control; the code-copy button made visible on touch and on
  focus (`opacity-0` until hover made it unreachable there). Marketing text
  raised from `text-[10px]` to the 12px step of the type scale.

## Before-and-after comparison

| | Before | After |
|---|---|---|
| Header height | 36px | **57px** (56 + 1px border), sticky |
| Drawer width | 136px (labels wrapped) | **272px @320**, **288px @375+** |
| Search dialog, 568x320 | `top: -65`, input off-screen | **`top: 16`, input at `y = 17`** |
| Search input height, portrait | 450px panel | 450px — unchanged, it already fit |
| Non-inline sub-44px targets, touch | 1,274 | **0** |
| Inline prose links < 44px | — | 9–27 per viewport, exempt under 2.5.8 |
| Sub-44px targets, mouse | 1,972 | 1,972 — **unchanged** |
| Reduced motion in built CSS | 0 occurrences | 1 block; 0.5s → 1e-05s, `transform: none` |
| `aria-current` on docs routes | absent | exactly 1 |
| Horizontal overflow, 80 probes | 0 | 0 |
| `npm run lint` | 5,638 problems (319 errors) | exit 0 |
| Shell files in version control | 0 of 14 | **14 of 14** |

Screenshots: `09-testing/screenshots/{before,after}/{mobile,tablet,desktop}`,
41 pairs. The two builds differ in exactly one file, so every difference is
attributable to the fix; all 41 pairs differ.

## Test results

| Check | Baseline | Final |
| - | - | - |
| Unit | 1,058 Python tests; gitignore contract 55 passed | **1,060** Python tests; gitignore contract **57 passed** (+2 tests, none weakened) |
| Integration | Python integration suite green | unchanged (untouched by this run) |
| End-to-end | `check:mobile` + `check:seo` via `nox -s website` | passed, with 5 new `check:mobile` assertions, each proved to fail on the defect |
| Lint / types | `tsc` clean; `eslint src scripts` 3 errors + 3 warnings; `npm run lint` 5,638 problems | `tsc` clean; **0 errors, 0 warnings**; `npm run lint` **exit 0** |
| Build | succeeded | succeeds; `nox -s website` passes end to end (22 SEO pages) |
| Accessibility | viewport meta correct; 0 overflow; no heading skips | unchanged, **plus**: 0 non-inline sub-44px targets on touch, 200% text reflow with no overflow, reduced motion honoured, `aria-current` present |

Verification also includes a fresh 7-interaction Playwright suite (all pass) and
an 80-probe sweep diffed against the pre-change control: no overflow, no
scroll-width change, no font change beyond the intended 10px → 12px.

## Remaining work

- **Unresolved issues:** none from this run. All nine findings are closed.
- **Deferred enhancements** (all deliberately out of scope, none a defect):
  - `env(safe-area-inset-*)` support. The site has no `viewport-fit=cover`, so
    nothing is clipped, but a notched device is inset by the browser rather than
    by the layout. Adding it is a design decision, not a repair.
  - A skip-to-content link. A keyboard user still tabs through the header on
    every page. Pre-existing and independent of responsiveness.
  - Announcing search result counts as a live region. `cmdk` provides listbox
    semantics; count changes are silent. Pre-existing.
  - Raising desktop sidebar rows from 32px to 44px. Not done on purpose: they
    are pointer targets and enlarging them would have changed the desktop design
    this run was told not to regress.
- **Screens that could not be accessed:** none. All ten routes render, including
  the 404. The legal pages render their draft notice, which is a content state
  (`legalReviewed: false` in `site.config.ts`) and an owner decision.
- **Testing limitations / browser gaps:**
  - **Chromium only.** Safari and Firefox were not run. `pointer-coarse`,
    `dvh` and `prefers-reduced-motion` are all supported in current versions, but
    iOS `100dvh` has a history of quirks a Chromium run cannot see.
  - **No real device.** Touch is emulated through Playwright's
    `hasTouch`/`isMobile`; the virtual-keyboard viewport shrink, iOS URL-bar
    collapse and 120Hz scroll behaviour were not observed. `dvh` safety was
    verified by resizing the viewport instead.
  - **No real assistive technology.** All accessibility results are automated or
    DOM-inspection based. NVDA/ JAWS / VoiceOver sessions are
    `accessibility-test-plan`'s territory and were not attempted.
  - **No full WCAG audit.** This run covers the mobile-relevant subset only.
  - **Desktop regression sweep** covers layout and targets, not pixels: it
    compares scroll width, overflow, font sizes and target counts per probe, not
    a visual diff.

### Two owner decisions, and how they were resolved

- **`allowedDevOrigins` was reverted.** During the run `next.config.ts` briefly
  set `allowedDevOrigins: ["**"]` to work around Next 16 blocking cross-origin dev
  assets (opening the dev server by IP or hostname served HTML that never
  hydrated: every button inert, no console error). The owner chose to remove the
  setting rather than broaden it, so `next.config.ts` is **unmodified** and
  `next dev` remains reachable only at `localhost`. This is a deliberate trade:
  previewing the dev server from another machine or a tunnel needs the setting
  back. Production builds were never affected either way.
- **No email address is published.** `SITE.contactEmail` is now empty. Every
  consumer already treated an empty value as "no address" and falls back to the
  contact form, so no page needed editing: verified on `/contact`,
  `/privacy-policy`, `/terms-of-service` and `/info` (0 addresses, 0 `mailto:`
  links).

### Required verification commands

```bash
uv run nox              # lint, typecheck, tests 3.10-3.14, build_check, prek
uv run nox -s website   # tsc, build, check:mobile, check:seo
uv run pytest tests/unit/test_gitignore_contract.py -q   # 57 passed
```
