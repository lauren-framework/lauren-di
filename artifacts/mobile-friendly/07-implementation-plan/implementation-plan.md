<!-- mf:status=DONE -->
# Implementation plan

How the seven enhancements become changes, in what order, with what verification
between each step.

## The central discipline

Two rules govern the whole plan:

1. **Separate the restore from the edits.** The root cause (MF-001/MF-002) means
   that tracking the files will re-enable *every* utility in `src/components/site/`
   at once — not only the nine measured as missing. If that lands in the same
   commit as the deliberate changes, no regression can be attributed. So step 2
   below is a build-and-diff with **no edits at all**.
2. **One change, one measurement.** Each step has a specific pass condition from
   the Phase 0/1 harnesses. A step is not done because it looks right.

## Steps

### Step 1 — Anchor the ignore rule and track the shell (ENH-001)

**Files:** `.gitignore` (root), and `git add website/src/components/site/`.

```diff
-# `nox -s docs` renders `docs/` + `mkdocs.yml` into `site/`.
-site/
+# `nox -s docs` renders `docs/` + `mkdocs.yml` into `site/`. The leading
+# slash anchors the pattern to the repository root: without it, the rule also
+# matched `website/src/components/site/`, which removed the documentation
+# site's shell components from version control and from Tailwind's scanner.
+/site/
```

**Pass conditions:**

```bash
git check-ignore website/src/components/site/site-header.tsx   # exit 1 (not ignored)
git ls-tree -r --name-only HEAD | grep -c 'website/src/components/site/'   # 14
git check-ignore site/index.html                                # still ignored (mkdocs contract)
uv run pytest tests/unit/test_gitignore_contract.py -q          # still 55 passed
```

The last line matters: `tests/unit/test_gitignore_contract.py` asserts `site/` is
ignored, and the anchored pattern must keep satisfying it.

### Step 2 — Rebuild and diff all 80 screenshots (no edits)

**No source changes.** Rebuild, re-shoot, compare to the baseline set.

```bash
cd website && npm run build
PORT=3320 node .next/standalone/server.js &
node artifacts/mobile-friendly/shoot.mjs http://localhost:3320 --out baseline-screenshots-after-restore
```

**Pass conditions:**
- The nine target utilities are present in the built CSS.
- Header measures 56px, drawer 288px, search dialog ≤ viewport — i.e. the three
  P0 symptoms resolve with no code edit.
- **Every other measurement is unchanged**: 0 horizontal overflow, same type
  sizes, same heading order.
- Any screenshot that differs *outside* the header/drawer/search regions is
  investigated and explained before proceeding.

This step is the single most valuable verification in the run. It is the only
point at which the collateral effect of the restore is isolated.

### Step 3 — Add the source and gate guards (ENH-002)

**Files:** `website/src/app/globals.css`,
`website/scripts/check-mobile.mjs`.

- `@source "../../components/site";` in `globals.css` (defence in depth — the
  path is relative to the stylesheet, per R1).
- Two assertions in `check-mobile.mjs`: header height ≥ 48px, drawer width ≥ 70%
  of viewport at phone widths.
- No existing assertion weakened.

**Pass conditions:** a deliberately-broken local build (temporarily reverting the
ignore anchor) now fails the mobile gate; the restored build passes it.

### Step 4 — Search overlay containment (ENH-003)

**Files:** `website/src/components/site/doc-search-dialog.tsx`.

- Keep `max-h-[400px]` on the list (compiles since step 1).
- Add a `dvh`-based cap on the dialog so containment has two independent layers.

**Pass conditions** at 320/375/430/768/1024:

```bash
node artifacts/mobile-friendly/interact.mjs http://localhost:3320
# probe-search-dialog-geometry: input.top >= 0, dialog.height <= viewportH
```

Before/after screenshots at 375×812 required, because this is the highest-harm
finding.

### Step 5 — Touch targets (ENH-004)

**Files:** `ui/button.tsx`, `site-header.tsx` (gap), `mobile-nav.tsx`
(link rows), `docs-sidebar.tsx`, `version-switcher.tsx`, `doc-copy-button.tsx`,
`site-footer.tsx`.

The widest-blast-radius step, deliberately after the geometry is settled so its
effect is attributable.

**Pass conditions:**
- `shoot.mjs` `smallTargets` per route drops to inline-prose links only.
- Copy control ≥ 44 × 44.
- Header gap ≥ 12px.
- **Desktop unchanged**: the 1280/1440/1920 probes match step 2 except for
  control hit areas that do not alter visual geometry.
- Icon overrides use `size-*`, not `h-*`/`w-*` (measured `tailwind-merge`
  constraint).

### Step 6 — Reduced motion (ENH-005)

**Files:** `website/src/app/globals.css` (one media query).

**Pass conditions:** `grep -c prefers-reduced-motion` on the built CSS ≥ 1; with
the feature emulated, the drawer appears without transform motion.

### Step 7 — Active header state (ENH-006)

**Files:** `website/src/components/site/site-header.tsx`.

Add `aria-current` plus a non-colour cue, derived from `usePathname()`.

**Pass conditions:** rendered DOM shows exactly one `aria-current="page"`; a
grayscale screenshot distinguishes the active link.

Sequenced after step 5 because both edit the same file's class strings.

### Step 8 — Lint hygiene (ENH-007)

**Files:** ESLint ignore config, `package.json`, `hooks/use-mobile.ts` (delete),
`mobile-nav.tsx` (resolve the effect error), `site-footer.tsx` /
`site-header.tsx` (remove unused directives).

**Pass conditions:**

```bash
cd website && npx eslint src scripts   # 0 errors, 0 warnings
grep -rn 'useIsMobile' src/            # no hits
```

### Step 9 — Full verification and report

- Re-run the whole suite: `uv run nox -s website`, `npx tsc --noEmit`,
  `npx eslint src scripts`, `uv run pytest -q` (Python side unaffected).
- Re-run all four harnesses; compare against baseline.
- Produce the before/after gallery and the Phase 11 report.

## Ordering rationale

| Step | Depends on | Why this position |
|---|---|---|
| 1 | — | Nothing can be reviewed until files are tracked |
| 2 | 1 | Isolates the restore's collateral effect |
| 3 | 2 | Guards are only meaningful once the state is known-good |
| 4 | 2 | Highest-harm fix, verified immediately after the state is known-good |
| 5 | 2, 3 | Wide blast radius; needs clean attribution |
| 6 | — | Independent, but sequenced to keep commits focused |
| 7 | 5 | Same file as step 5 |
| 8 | 1 | The unused directives live in files step 1 tracked |
| 9 | all | — |

## Commit strategy

Each step is one commit, so any regression bisects to a single change:

1. `chore(website): anchor the site/ ignore rule and track the site shell`
2. *(verification only — no commit)*
3. `build(website): scan the site shell explicitly and assert shell geometry in the mobile gate`
4. `fix(website): keep the docs search overlay inside the viewport`
5. `feat(website): raise touch targets to 44px without moving desktop geometry`
6. `feat(website): honour prefers-reduced-motion`
7. `feat(website): expose the active section in the header navigation`
8. `chore(website): make npm run lint a usable gate`

Each message says why, per the project's convention.

## Rollback

| Step | Revert cost |
|---|---|
| 1 | one line + `git rm --cached` (but reverting re-breaks everything) |
| 2 | n/a |
| 3 | two small additive changes |
| 4 | one file, additive classes |
| 5 | one file + 6 call sites — the only non-trivial revert |
| 6 | one CSS block |
| 7 | one attribute + one class |
| 8 | config + one deleted file |

## What must not happen

- Editing `src/components/site/` **before** step 1 (no diff, no review).
- Bundling step 5 into step 4 (unattributable geometry changes).
- Weakening `check-mobile.mjs`'s existing assertions to make the gate pass.
- Adding an `eslint-disable` to satisfy step 8.
- Using `h-11 w-11` to enlarge an icon button (measured: does not override
  `size-9`).
- Introducing `useIsMobile` for layout.
- Changing any breakpoint.
