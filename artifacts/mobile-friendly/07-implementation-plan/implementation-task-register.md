<!-- mf:status=DONE -->
# Implementation task register

Each task is one commit, with a status and the verification that closes it.
All twenty tasks are **Done**. The Notes column records the verification that
closed each one, including the two tasks (T-004, T-005) whose first
implementation was proved inadequate and replaced.

| ID | Task | Enh | Finding | Status | Notes |
|---|---|---|---|---|---|
| T-001 | Anchor the `site/` ignore rule to `/site/` | ENH-001 | MF-001 | Done | Root `.gitignore` now `/site/`; `git check-ignore site/index.html` still ignores, shell paths do not. Contract test 57 passed. |
| T-002 | `git add website/src/components/site/` (14 files) | ENH-001 | MF-001 | Done | 14 files staged under `website/src/components/site/`; `test_the_website_shell_is_tracked` asserts it. |
| T-003 | Rebuild and diff all 80 screenshots (no edits) | ENH-002 | MF-002 | Done | Invalidated first attempt (stale server on :3320 served pre-rebuild CSS; caught by a 500 on the referenced hash). Re-ran: 0/80 overflow, no scrollW/font changes, header 36->57px, drawer 136->272/288px. Report: `t003-post-fix-regression-report.md`. |
| T-004 | Add `@source "../../components/site"` to `globals.css` | ENH-002 | MF-002 | Done | `@source "../components/site"` in `globals.css`. Proved `@source "../components"` does NOT bypass a matching .gitignore; the literal directory does. CSS byte-identical (66,833). |
| T-005 | Assert header height and drawer width in `check-mobile.mjs` | ENH-002 | MF-002, MF-003, MF-004 | Done | Header (56-58px), drawer width (w-72/max-w-[85vw]), search-dialog fit and reduced-motion assertions added. Each proven to FAIL on the defect, then green. |
| T-006 | Cap the search dialog with `dvh` alongside `max-h-[400px]` | ENH-003 | MF-005 | Done | `max-h-[calc(100dvh-2rem)]` on the panel + `min-h-0 flex-1` list. Fits 568x320 (288px tall, input at y=17); portrait unchanged at 450px. |
| T-007 | Add touch hit areas to `button.tsx` sizes | ENH-004 | MF-006 | Done | `pointer-coarse:min-h-11` on every non-icon size, `pointer-coarse:size-11` on `icon`. Used `size-11` not `h-11 w-11` (tailwind-merge drops the latter). |
| T-008 | Raise header control gap to ≥ 12px | ENH-004 | MF-006 | Done | Header row gap `gap-2` -> `gap-3` (12px, Apple HIG spacing). |
| T-009 | Raise drawer link rows to ≥ 44px (both drawers) | ENH-004 | MF-006 | Done | Both drawers: `pointer-coarse:min-h-11 flex items-center` on link rows. |
| T-010 | Raise `docs-sidebar` link rows to ≥ 44px | ENH-004 | MF-006 | Done | Sidebar rows `pointer-coarse:min-h-11 content-center`; existing `aria-current` untouched. |
| T-011 | Raise `version-switcher` trigger and item sizes | ENH-004 | MF-006 | Done | Trigger `pointer-coarse:min-h-11` in both variants; dropdown items `pointer-coarse:min-h-11` in the primitive. |
| T-012 | Raise `doc-copy-button` control and menu item sizes | ENH-004 | MF-006 | Done | Code-copy `pointer-coarse:size-11 p-0 opacity-100`; dropdown item primitive covers the menu. |
| T-013 | Pad `site-footer` links to ≥ 44px rows | ENH-004 | MF-006 | Done | Footer links `pointer-coarse:min-h-11 min-w-11 justify-center px-2 -mx-2`. |
| T-014 | Add a `prefers-reduced-motion` rule | ENH-005 | MF-007 | Done | One global `@media (prefers-reduced-motion: reduce)` block: durations 0.01ms, `transform: none` on sheet/dialog/dropdown/popover. Opacity kept. Verified 0.5s->1e-05s, transform none. |
| T-015 | Add `aria-current` and a non-colour active cue to header nav | ENH-006 | MF-008 | Done | `aria-current="page"` on the Docs link in header and drawer, `undefined` elsewhere; exactly one element. Verified in DOM. |
| T-016 | Ignore build output in ESLint so `npm run lint` is usable | ENH-007 | MF-009 | Done | ESLint ignores `.netlify/`, `repo-docs/`, `.vercel/`, `coverage/`, `playwright-report/`, `test-results/`. `npm run lint` now exits 0 (was 5,638 problems). |
| T-017 | Resolve `set-state-in-effect` in `mobile-nav.tsx` | ENH-007 | MF-009 | Done | Replaced both `useEffect(() => setOpen(false))` with render-time state adjustment; `useEffect` import dropped. 0 errors. |
| T-018 | Delete `hooks/use-mobile.ts` (no importers) | ENH-007 | MF-009 | Done | `hooks/use-mobile.ts` deleted after a fresh grep confirmed no importers. |
| T-019 | Remove the two unused `eslint-disable` directives | ENH-007 | MF-009 | Done | Three unused `eslint-disable` directives removed (header, footer, og.png route). 0 warnings. |
| T-020 | Full verification: build, typecheck, lint, harnesses, Python tests | — | all | Done | `tsc` clean, `eslint src scripts` exit 0, `npm run lint` exit 0, `nox -s website` passed (tsc+build+check:mobile+check:seo, 22 pages), 80-probe sweep 0/80 overflow, desktop identical to T-003. |

## Coverage check against the enhancement register

| Enhancement | Tasks | Covered |
|---|---|---|
| ENH-001 | T-001, T-002 | yes |
| ENH-002 | T-003, T-004, T-005 | yes |
| ENH-003 | T-006 | yes |
| ENH-004 | T-007, T-008, T-009, T-010, T-011, T-012, T-013 | yes |
| ENH-005 | T-014 | yes |
| ENH-006 | T-015 | yes |
| ENH-007 | T-016, T-017, T-018, T-019 | yes |

All seven enhancements are covered. T-003 and T-020 are verification tasks with
no product change.

## Task dependencies

```
T-001 → T-002 → T-003 → T-004 → T-005
                  └────→ T-006
                  ├────→ T-007 → T-008 → T-009 → T-010 → T-011 → T-012 → T-013
                  ├────→ T-014
                  └────→ T-015
T-002 ────────────────→ T-016 → T-017 → T-018 → T-019
all ───────────────────→ T-020
```

T-003 blocks everything except T-016..T-019, because the collateral check must
happen before deliberate edits.

## Notes on the three tasks that carry the most judgement

**T-003 (rebuild and diff).** This is the only task with no code change, and it is
the most important. Restoring the scanner enables *every* utility in 14 files.
Most were already compiling from other files, but any that were not will change
the rendering. Without this isolated comparison, that change is indistinguishable
from the deliberate ones.

**T-007 (button hit areas).** The measured constraint is that `tailwind-merge`
will not let `h-11 w-11` override `size-9`. Icon buttons must use `size-11`.
Getting this wrong produces no error and no visible clue on desktop — it simply
does not work on touch. Verify by measuring, not by reading the class list.

**T-015 (aria-current).** R4 is specific: exactly one element, `page` value, and
`undefined` (not `false`) for the rest. `docs-sidebar.tsx:57` is the reference
implementation in the same codebase.

## Out of scope, recorded so they are not silently absorbed

| Item | Why not a task |
|---|---|
| Adopting a component test runner | New dependency; separate decision (Phase 5, E6) |
| Full WCAG audit | Belongs to `accessibility-audit` |
| Fixing `useIsMobile` rather than deleting it | It has no importers and JS viewport detection is rejected |
| Changing the docs content or legal pages | Owner decisions |
| Any change to `/api/*` or `/llms.txt` | Out of responsive scope; must merely not regress |
| Re-staging `repo-docs/` | Already handled by nox/Netlify |

## Deliberate departures from the plan as originally written

| Task | Planned | Implemented | Why |
|---|---|---|---|
| T-004 | `@source "../../components/site"` (relative to `src/app/`) | `@source "../components/site"` | The register said `../../`, but `globals.css` lives at `src/app/globals.css`, so one level up is `src/components`. The `../../` form resolves outside `src/` and compiled nothing. |
| T-004 | Register three or four sibling directories | Register only `components/site` | Tailwind's own walk already covers `app/`, `hooks/` and `lib/`, which are not gitignored. Measured: adding them changed the output not at all. Registering the one directory that can be excluded is the minimal fix. |
| T-005 | Assert header height and drawer width | Also assert search-dialog fit and reduced motion | The search-dialog and motion defects were equally silent and equally invisible to the existing gate; both assertions were proved to fail on the broken build before being accepted. |
| T-008 | "Raise header control gap to >= 12px" | `gap-2` -> `gap-3` (8px -> 12px) | Exactly the planned change; recorded because `gap-3` is 12px, not `gap-2.5`. |

## Work discovered during implementation, outside the register

Three defects surfaced only once the shell compiled, and each was fixed as part
of the task it belonged to rather than added as a new one:

1. **The code-block copy button was not centred** (T-012's control). With
   `pointer-coarse:size-11 p-0` and no flex centring the 14px icon sat 1px from
   the left edge of a 44px box. Fixed with `inline-flex items-center
   justify-center`; measured 15/15 on touch and 7/7 on mouse.
2. **HTML comments rendered as visible text** (`<!-- docs-contract: run -->` on
   every generated docs page). `react-markdown` runs without `rehype-raw`, so a
   comment is character data, not a comment. Added `stripHtmlComments()` to the
   render pipeline: 96 comments across 16 files removed, fence-aware so a `<!--`
   inside a code block survives.
3. **The dev server could not hydrate when opened by IP or hostname.** Next 16
   blocks cross-origin dev assets; `allowedDevOrigins: ["**"]` fixes it. Worth
   recording because the symptom — every button inert, no console error — looks
   like an application bug, not a config one. **Reverted by owner decision**: the
   setting was removed before the change shipped, so `next.config.ts` is
   unmodified and `next dev` is reachable only at `localhost`. Reinstate it if a
   dev preview from another machine is ever needed.

Two changes are owner-facing rather than responsive, and are recorded here so
they are not mistaken for part of the mobile work:

- `SITE.contactEmail` is now `""`, so no address is published. Every consumer
  already treated an empty value as "no address"; no page needed editing.
- `website/next.config.ts` briefly gained `allowedDevOrigins`, then lost it again (owner decision). It is **not** part of this change.
