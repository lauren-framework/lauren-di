<!-- mf:status=DONE -->
# Acceptance criteria

Machine-checkable acceptance for each enhancement. Every criterion names the
command and the expected output, so "done" is not a judgement call.

## ENH-001 — Site shell tracked

| # | Criterion | Command | Expected |
|---|---|---|---|
| AC-1.1 | The directory is no longer ignored | `git check-ignore website/src/components/site/site-header.tsx` | exit 1, no output |
| AC-1.2 | All 14 files are in the tree | `git ls-tree -r --name-only HEAD \| grep -c 'website/src/components/site/'` | `14` |
| AC-1.3 | mkdocs output still ignored | `git check-ignore site/index.html` | prints the path |
| AC-1.4 | The project's gitignore contract still passes | `uv run pytest tests/unit/test_gitignore_contract.py -q` | `55 passed` |
| AC-1.5 | No source file under `website/src` is ignored | `git status --porcelain --ignored=matching website/src \| grep '^!!'` | no output |

## ENH-002 — Shell utilities compile, and the gate notices

| # | Criterion | Command | Expected |
|---|---|---|---|
| AC-2.1 | `h-14` is generated | `grep -c '\.h-14{' website/.next/static/css/*.css` | ≥ 1 |
| AC-2.2 | `w-72`, `w-80` generated | `grep -c '\.w-72{'`, `grep -c '\.w-80{'` | ≥ 1 each |
| AC-2.3 | `size-8` generated | `grep -c '\.size-8{'` | ≥ 1 |
| AC-2.4 | `max-h-[400px]` generated | `grep -c '400px'` | ≥ 1 |
| AC-2.5 | `max-w-[85vw]`, `max-w-[90vw]` generated | `grep -c '85vw'`, `grep -c '90vw'` | ≥ 1 each |
| AC-2.6 | Header is 56px at every viewport | `node artifacts/mobile-friendly/geometry.mjs` | `headerInner.h === 56` |
| AC-2.7 | Drawer is 272–288px at 375px | `node artifacts/mobile-friendly/interact.mjs` | `probe-hamburger-drawer-box.width` in [272, 288] |
| AC-2.8 | No horizontal overflow anywhere | `shoot.mjs` | `horizontalOverflow: false` on all 80 |
| AC-2.9 | The gate fails a broken build | temporarily revert the ignore anchor, run `npm run check:mobile` | non-zero exit |
| AC-2.10 | Existing gate assertions intact | `git diff website/scripts/check-mobile.mjs` | additions only, no removals |

## ENH-003 — Search overlay contained

| # | Criterion | Command | Expected |
|---|---|---|---|
| AC-3.1 | Input visible on open at 375×812 | `interact.mjs` → `probe-search-dialog-geometry` | `input.top >= 0` |
| AC-3.2 | Dialog fits the viewport | same | `dialog.height <= 812` |
| AC-3.3 | Same at 320, 430, 768, 1024 | `geometry.mjs` at each width | `dialog.height <= viewportH`, `input.top >= 0` |
| AC-3.4 | Result list stays capped | same probe | `list` height ≤ 400 or ≤ dialog height |
| AC-3.5 | Search still returns results | `interact.mjs` → `probe-search-results` | ≥ 1 result for `"scop"` |
| AC-3.6 | Radix behaviour preserved | manual/DOM | Escape closes; backdrop closes; focus trapped |
| AC-3.7 | Before/after screenshots exist | file check | both present in `09-testing/screenshots/` |

## ENH-004 — Touch targets

| # | Criterion | Command | Expected |
|---|---|---|---|
| AC-4.1 | Copy control ≥ 44 × 44 | `shoot.mjs` `smallTargets` | no entry for "Copy code block" under 44 |
| AC-4.2 | Footer links ≥ 44px tall | same | no footer link under 44 |
| AC-4.3 | Drawer links ≥ 44px tall | `interact.mjs` | link `h >= 44` |
| AC-4.4 | Sidebar links ≥ 44px | `shoot.mjs` | no sidebar link under 44 |
| AC-4.5 | Header controls ≥ 44px hit area | `shoot.mjs` | hamburger/search/theme not under 44 |
| AC-4.6 | Header gap ≥ 12px | DOM computed style | `gap >= 12px` |
| AC-4.7 | Icon override uses `size-*` | `git diff` on `button.tsx`, call sites | no `h-11 w-11` on an icon button |
| AC-4.8 | Remaining sub-44 targets are inline prose links only | `shoot.mjs` | every remaining entry has an inline ancestor |
| AC-4.9 | Desktop geometry unchanged | compare step-2 vs final screenshots at 1280/1440/1920 | only hit areas differ, not visual size |

## ENH-005 — Reduced motion

| # | Criterion | Command | Expected |
|---|---|---|---|
| AC-5.1 | The rule exists in built CSS | `grep -c 'prefers-reduced-motion' .next/static/css/*.css` | ≥ 1 |
| AC-5.2 | Drawer has no transform motion when emulated | Chromium with the feature emulated | no slide/zoom |
| AC-5.3 | Opacity change retained | same | still a visible transition |
| AC-5.4 | Users without the preference still see motion | default context | animation present |

## ENH-006 — Active header state

| # | Criterion | Command | Expected |
|---|---|---|---|
| AC-6.1 | Exactly one link has `aria-current` | rendered DOM | `count === 1` |
| AC-6.2 | Its value is `page` | same | `"page"` |
| AC-6.3 | It is the correct link | navigate to `/docs/0.1.0/getting-started` | the "Get started" link |
| AC-6.4 | Others have no attribute | same | `null` (not `"false"`) |
| AC-6.5 | Non-colour cue present | grayscale screenshot | active link distinguishable |
| AC-6.6 | Derived, not stored | code review | uses `usePathname()`, no new `useState` |
| AC-6.7 | Sidebar unchanged | rendered DOM | still correct |

## ENH-007 — Lint hygiene

| # | Criterion | Command | Expected |
|---|---|---|---|
| AC-7.1 | Source lint is clean | `npx eslint src scripts` | exit 0, 0 problems |
| AC-7.2 | `npm run lint` is usable | `npm run lint` | 0 problems (or only intentional ones) |
| AC-7.3 | Build output not linted | `npm run lint 2>&1 \| grep -c '.netlify'` | 0 |
| AC-7.4 | Dead hook removed | `grep -rn 'useIsMobile' website/src/` | no output |
| AC-7.5 | No new suppressions | `git diff \| grep -c 'eslint-disable'` | ≤ 0 (removals only) |
| AC-7.6 | Unused directives gone | `npx eslint src scripts` | no "unused eslint-disable" warnings |

## T-020 — Whole-run verification

| # | Criterion | Command | Expected |
|---|---|---|---|
| AC-20.1 | TypeScript clean | `cd website && npx tsc --noEmit` | exit 0 |
| AC-20.2 | Source lint clean | `npx eslint src scripts` | exit 0 |
| AC-20.3 | Production build succeeds | `npm run build` | exit 0 |
| AC-20.4 | Project website gate green | `PORT=3320 uv run nox -s website --no-venv -- --skip-browser` | exit 0 |
| AC-20.5 | Python suite unaffected | `uv run pytest -q` | same pass count as baseline |
| AC-20.6 | All 80 probes overflow-free | `shoot.mjs` | `horizontalOverflow: false` × 80 |
| AC-20.7 | Heading order still legal | `shoot.mjs` | no `headingSkip` |
| AC-20.8 | Body font still 16px | `shoot.mjs` | `bodyFont: "16px"` |
| AC-20.9 | Contact inputs still 16px | DOM | `16px` |

## Cross-cutting: preservation criteria

These must hold after every task, not only at the end.

| # | Property | Baseline value | Command |
|---|---|---|---|
| PC-1 | No horizontal overflow | 0/80 | `shoot.mjs` |
| PC-2 | No heading skips | 0 | `shoot.mjs` |
| PC-3 | Body font | 16px | `shoot.mjs` |
| PC-4 | Prose type | p 14, li 16, h1 24→30 | `shoot.mjs` |
| PC-5 | Input font | 16px | DOM |
| PC-6 | Breakpoint handovers | `md` nav, `lg` sidebar, `xl` TOC | screenshots |
| PC-7 | Nested slug renders at 320px | yes | screenshot |
| PC-8 | Playground JSON contained | yes | screenshot |
| PC-9 | Focus ring visible | yes | screenshot |
| PC-10 | No JS viewport detection | true | `grep -rn useIsMobile src/` |

## Definition of done

The run is done when:

1. Every AC above passes.
2. Every PC above still holds.
3. The before/after gallery exists for the four visual findings (header, primary
   drawer, docs drawer, search dialog).
4. `uv run nox` (the Python gate) is still green — this run touches the website
   and `.gitignore`, both of which the Python toolchain checks.
5. No gate was weakened, no assertion deleted, no suppression added to make
   something pass.

Criterion 5 is the one that cannot be verified by a command, and is the one that
matters most. It is restated in the Phase 11 report against the actual diff.
