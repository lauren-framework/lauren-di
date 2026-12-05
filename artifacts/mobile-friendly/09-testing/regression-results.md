<!-- mf:status=DONE -->
# Regression results

Nothing that worked before this run may be broken after it. This file records
what was re-run and what changed. The reference point is the Phase 0 baseline in
`00-reconnaissance/baseline-screenshots/probe-report.json`, captured before any
edit, and the T-003 control run captured after the repository-level fix but
before the component work.

## Automated checks

| Check | Baseline | Now | Verdict |
|---|---|---|---|
| `npx tsc --noEmit` | clean | clean | unchanged |
| `npx eslint src scripts` | 3 errors, 3 warnings | 0, 0 | improved |
| `npm run lint` | 5,638 problems (319 errors) | exit 0 | improved — generated dirs now ignored |
| `npm run build` | succeeds | succeeds | unchanged |
| `check:mobile` | passes (fewer assertions) | passes (5 more assertions) | strengthened |
| `check:seo` | passes, 22 pages | passes, 22 pages | unchanged |
| `nox -s website` | not previously run in this run | passes end to end | added evidence |
| `pytest tests/unit/test_gitignore_contract.py` | 55 passed | 57 passed | +2 tests, none weakened |
| Python suite | 1,058 tests | 1,060 tests | +2: the two new gitignore-contract tests; `test_documented_test_count` caught the stale figure in `AGENTS.md`, which was updated |

No gate was weakened to reach green: no threshold lowered, no assertion deleted,
no `# noqa` added, no session narrowed. The three places a gate *did* change are
all strengthenings, and each was proved to fail against the defect before being
kept:

1. `check-mobile.mjs` gained five assertions (header height, drawer width, search
   dialog fit, reduced motion, and no rendered HTML comment).
2. `test_gitignore_contract.py` gained two tests, and its in-test gitignore
   matcher learned leading-slash anchoring. The matcher was fixed because the
   anchored `/site/` rule is *correct* and the matcher was wrong; the two
   original assertions it guards were kept and still pass.
3. `eslint.config.mjs` ignores generated directories instead of linting them.

## Visual regression

The 80-probe sweep (10 routes x 8 viewports) was diffed against the T-003
control:

| Metric | Change |
|---|---|
| Horizontal overflow | 0 new, 0 fixed — 0/80 both runs |
| `documentElement.scrollWidth` | no change on any of the 80 probes |
| Body font size | 16px on 80/80 both runs |
| Non-200 responses | the same eight deliberate 404s |
| Sub-44px targets, mouse viewports | unchanged (1,972) |
| Sub-44px targets, touch viewports | 1,274 → 234 |

Desktop is pixel-identical. That is the direct consequence of using
`pointer-coarse:` rather than an unconditional size change: the utilities only
apply where the pointer is coarse.

The two intentional desktop differences are content, not layout:

- The header navigation now renders (it was one of the fourteen untracked files).
  This added 3 sub-44px elements per desktop probe — the header nav links, which
  are 32px tall under a mouse pointer.
- The `v0.1.0`, `Ctrl K` and `latest` chips moved from `text-[10px]` to
  `text-xs` (12px). This is why `tinyText` changed on all 80 probes; 12px is the
  smallest size the type scale defines.

Both are recorded as intended changes rather than accepted as tolerable drift.

## Behavioural regressions specifically checked

| Risk introduced by the fix | Check | Result |
|---|---|---|
| Re-enabling 14 files' utilities changes unrelated layout | full 80-probe sweep + element-level overflow walk | no overflow, no scroll-width change |
| `@source` double-registers utilities | compiled CSS byte comparison | 66,833 bytes before and after adding the directive — it is idempotent |
| `tailwind-merge` drops the new classes | computed style of every changed control | each floor applies (44px measured, not inferred from the class list) |
| The drawer no longer closes on navigate after replacing `useEffect` | Playwright: tap a drawer link, then inspect the drawer | closed |
| `stripHtmlComments()` eats code samples containing `<!--` | parse an HTML comment inside a fenced block | preserved; 0 of 16 files changed fence count |
| A rendered HTML comment ever reaches a page again | `check:mobile` asserts the rendered body of every doc page contains no `<!--` | assertion proved to fail on 44 probes with the stripper removed, green with it restored |
| Clearing `contactEmail` breaks a page | render `/contact`, `/privacy-policy`, `/terms-of-service`, `/info` | 0 emails, 0 `mailto:` links, no error; the prose falls back to the form |
| Removing `hooks/use-mobile.ts` breaks an import | grep for `use-mobile` after deletion | no importers; `tsc` clean |
| The new reduced-motion block affects normal motion | open the drawer with `reducedMotion: "no-preference"` | 0.5s and a translated matrix, as before |

## What was *not* regression-tested

- **Real devices.** All measurements are Playwright with touch emulation.
- **Safari and Firefox.** Chromium only. `pointer-coarse` and `dvh` are
  supported in all three, but `100dvh` in particular has a history of iOS
  quirks that a Chromium run cannot see.
- **Scroll performance on a low-end phone.** The added utilities do not add
  paint work, but this was not measured.
- **The `examples/apps` host applications and the Python package itself.** Not
  touched by this run; `nox -s website` covers only the site.
