<!-- mf:status=DONE -->
# Implementation log

What changed, why, and what is left undone. Task ids refer to
`07-implementation-plan/implementation-task-register.md`; findings to
`02-findings/findings.md`.

## New dependencies

**None.** Every fix extends the existing stack — Tailwind 4 utilities
(`pointer-coarse:`, `min-h-*`, `size-*`, `dvh`), one CSS media query, and React's
documented render-time state adjustment. No package was added to
`website/package.json` and no runtime dependency was added to the Python package.

## Root cause and the four changes that matter

The run had one root cause with two independent consequences. Root
`.gitignore` line 37 was `site/`, intended for the mkdocs output at the
repository root. Unanchored, the pattern matches a directory of that name at any
depth, so it also matched `website/src/components/site/`:

1. **Version control:** all fourteen site-shell components were untracked. A
   clean clone could not build the app at all. (`git ls-tree -r HEAD | grep -c
   'website/src/components/site/'` returned 0 against 50 tracked files under
   `website/src/`.)
2. **Theming:** Tailwind 4's scanner honours `.gitignore` and skips ignored
   paths, so none of those fourteen files contributed utilities.

Consequence 2 is what produced most of the visible defects, and it is why
several findings turned out to be symptoms rather than independent bugs:

| Finding | Was | Because | Fix |
|---|---|---|---|
| MF-001 | Header 36px instead of 56px | `h-14` never compiled | T-001 (anchoring) |
| MF-002 | Sidebar/drawer 136px wide | `w-72`/`max-w-[85vw]` never compiled | T-001 |
| MF-004 | Version menu landed at 264px by accident | `w-64` never compiled | T-001 |
| MF-005 | Search dialog 450px tall in a 320px landscape viewport | `max-h-[400px]` absent *and* no viewport cap | T-001 + T-006 |

## Files changed

### Root

- **`noxfile.py`** — `RUFF_TARGETS` gained `website/scripts`. Found while
  committing: `prek run --all-files` formats every `*.py` it can see, but the
  `lint` session did not name the site's Python tooling, so the two gates
  disagreed and the first full `nox` run after a commit failed on
  `website/scripts/release_docs.py` — a file nobody had edited. The existing
  contract `test_lint_and_format_check_the_same_corpus` is exactly about this,
  and it now holds for one more directory. That file was formatted once as a
  catch-up.
- **`website/.gitignore`** — ignores `test-results/`, `playwright-report/` and
  `coverage/`, which Playwright and the coverage run write. `eslint.config.mjs`
  already ignored them for the same reason.
- **`.gitignore`** (T-001) — `site/` → `/site/`, with a comment naming both
  consequences. The mkdocs contract is intact: `site/index.html` is still
  ignored.
- **`tests/unit/test_gitignore_contract.py`** (T-001) — its in-test gitignore
  matcher did not implement leading-slash anchoring, so the anchored pattern
  broke two existing assertions. The matcher was fixed (not the gate), and two
  regression tests added: `test_no_ignore_rule_hides_application_source` walks
  every source root and fails if any shipped source file is ignored, and
  `test_the_website_shell_is_tracked` pins the fourteen files. 57 passed. Both
  new tests were proved to fail against the old unanchored pattern.

### `website/src/components/site/` — fourteen files now tracked (T-002)

`contact-form`, `doc-copy-button`, `doc-pager`, `doc-search-dialog`, `doc-toc`,
`docs-sidebar`, `legal-page`, `mcp-playground`, `mobile-nav`, `site-footer`,
`site-header`, `theme-toggle`, `version-badge`, `version-switcher`.

Content edits in seven of them (T-007..T-015): touch-target floors, `aria-current`,
and the drawer close-on-navigate rewrite. Listed individually below.

### Styling

- **`website/src/app/globals.css`**
  - `@source "../components/site"` (T-004) — second line of defence so the
    compiled CSS cannot depend on version-control state. Measured: a literal
    path to the ignored directory bypasses the exclusion, a glob through the
    parent (`../components`) does not.
  - `@media (prefers-reduced-motion: reduce)` block (T-014) — durations to
    0.01ms, `transform: none` on sheet/dialog/dropdown/popover, opacity kept so
    a state change stays perceivable.

### Shared primitives (T-007, T-011, T-012)

- **`ui/button.tsx`** — `pointer-coarse:min-h-11` on `default`/`sm`/`lg`,
  `pointer-coarse:size-11` on `icon`, plus `pointer-coarse:min-w-11` on `sm` so
  icon-only small buttons are not 38px wide. `size-11` is used deliberately:
  `tailwind-merge` does not let `h-11 w-11` override `size-9`.
- **`ui/dropdown-menu.tsx`** — `pointer-coarse:min-h-11` on the item primitive.
- **`ui/input.tsx`** — `pointer-coarse:min-h-11`.

### Components

- **`site-header.tsx`** — `aria-current="page"` on the Docs link (T-015);
  `pointer-coarse:min-h-11` on the brand link; row gap `gap-2` → `gap-3`
  (T-008); unused `eslint-disable` removed (T-019).
- **`mobile-nav.tsx`** — both drawers' link rows to `pointer-coarse:min-h-11`
  (T-009); `aria-current` in the drawer (T-015); **both**
  `useEffect(() => setOpen(false), [pathname])` calls replaced with render-time
  state adjustment (T-017), which also removes the effect's after-paint flash;
  `useEffect` import dropped.
- **`docs-sidebar.tsx`** — link rows `pointer-coarse:min-h-11 content-center`
  (T-010). Its existing `aria-current` was already correct and was not touched.
- **`version-switcher.tsx`** — `pointer-coarse:min-h-11` on both trigger
  variants (T-011).
- **`site-footer.tsx`** — link rows `pointer-coarse:min-h-11 min-w-11
  justify-center px-2 -mx-2` (T-013); brand link `pointer-coarse:min-h-11`;
  unused `eslint-disable` removed (T-019).
- **`doc-search-dialog.tsx`** — `max-h-[calc(100dvh-2rem)] overflow-y-auto` on
  the panel and `min-h-0 flex-1` on the list (T-006).
- **`contact-form.tsx`** — the mailto fallback link gets
  `pointer-coarse:min-h-11 inline-flex items-center` (T-007's non-button case).
- **`markdown.tsx`** — code-block copy button centred
  (`inline-flex items-center justify-center`) and given a 44px touch box
  (T-012); new `stripHtmlComments()` applied before parsing.
- **`version-badge.tsx`** — the `text-[10px]` chips raised to `text-xs`.

### Config

- **`eslint.config.mjs`** (T-016) — ignore `.netlify/`, `repo-docs/`,
  `.vercel/`, `coverage/`, `playwright-report/`, `test-results/`. `npm run lint`
  went from 5,638 problems (319 errors, all in generated files) to a clean exit.
- **`next.config.ts`** — **not modified**. During the run this briefly set
  `allowedDevOrigins: ["**"]`, because Next 16 blocks cross-origin dev assets:
  opening the dev server by IP or hostname served HTML that never hydrated React,
  so every button was inert with no error. The owner chose to remove the setting
  rather than broaden it, so `next dev` is reachable only at `localhost` again.
  Reinstating it is a one-line change if a remote dev preview is ever needed.
  Production builds were never affected.
- **`site.config.ts`** — `contactEmail` emptied, so no address is published.
  Every consumer already treated `""` as "no address": `/contact`, the contact
  form, the API error payload and the legal pages all degrade to the contact
  form alone. No page needed editing.
- **`scripts/check-mobile.mjs`** (T-005, T-006, T-014) — five new assertions:
  header height 56–58px, drawer width `w-72` clamped by `max-w-[85vw]`, search
  dialog and its input fully on screen, reduced motion neutralised, and no HTML
  comment rendered as visible text. A
  short-landscape viewport (568×320) was added because the search-dialog defect
  is only reachable there. Every assertion was proved to fail against the defect
  before being kept; no existing assertion was weakened.

### Deleted

- **`website/src/hooks/use-mobile.ts`** (T-018) — `useIsMobile`, no importers,
  and it was one of the three lint errors. Deleted rather than fixed: JS viewport
  detection is the pattern the CSS breakpoints already replace.

## Discovered during implementation, outside the register

1. **Code-copy icon not centred.** With `pointer-coarse:size-11 p-0` and no flex
   centring, the 14px icon sat 1px from the left of a 44px box (29px right gap).
   Fixed with `inline-flex`; measured 15/15 on touch, 7/7 on mouse.
2. **HTML comments rendered as visible text.** `<!-- docs-contract: run -->`
   appeared between code blocks on every generated docs page. `react-markdown`
   runs without `rehype-raw`, so a comment is character data, not a comment.
   `stripHtmlComments()` removes them before parsing: 96 comments across 16 files
   gone, fence-aware so sample code containing `<!--` is preserved (verified: no
   file changed its fence count). `check:mobile` now asserts the rendered body of
   every doc page contains no `<!--`; removing the stripper makes it fail on 44
   probes. Stripping at render was chosen over adding a
   raw-HTML pipeline, which would execute embedded markup.
3. **Dev server inert when opened by IP.** Diagnosed, worked around for the
   duration of the run, then reverted at the owner's direction. See
   `next.config.ts` above.

## Verification

| Check | Result |
|---|---|
| `npx tsc --noEmit` | clean |
| `npx eslint src scripts` | exit 0, 0 errors, 0 warnings (was 3 errors, 3 warnings) |
| `npm run lint` | exit 0 (was 5,638 problems) |
| `nox -s website` | passed: tsc + build + check:mobile + check:seo (22 pages) |
| 80-probe sweep (8 viewports × 10 routes) | 0/80 horizontal overflow; 16px body font on all 80; the only non-200 responses are the eight deliberate 404 probes |
| Desktop regression vs T-003 control | identical: no scroll-width, overflow, font or target-count change at 1024/1280/1440/1920 |
| Touch targets, touch viewports | 1,274 → 234 sub-44px elements; every remaining one is an inline prose link |
| Touch targets, mouse viewports | unchanged at 1,972 — `pointer-coarse` keeps desktop geometry identical |
| `tests/unit/test_gitignore_contract.py` | 57 passed (55 before, +2 new) |
| Reduced motion | 0.5s → 1e-05s durations, `transform: none` |
| `aria-current` | exactly one element on docs routes, none elsewhere |
| Emails in rendered pages | none on `/contact`, `/privacy-policy`, `/terms-of-service`, `/info` |

## Limitations and what was deliberately not done

- **Inline prose links stay sub-44px.** WCAG 2.5.8 exempts a target that sits
  inside a sentence, and padding them would break the text flow. They are the
  entire remaining population on mobile.
- **Desktop sidebar links stay 32px tall.** They are pointer targets;
  `pointer-coarse` means the mouse experience is pixel-identical to before.
  Raising them unconditionally would have regressed desktop density for no
  accessibility gain.
- **The search dialog's 450px portrait height is unchanged.** It fits every
  portrait phone in the matrix; only short landscape needed the `dvh` cap.
- **No component test runner was added.** Every assertion added lives in
  Playwright against a built server, which the project already runs in CI. A
  unit-test runner is a new dependency and a separate decision.
- **The legal pages remain drafts** (`legalReviewed: false`). Reviewing them is
  an owner decision, not a responsive defect; `check:seo` warns about it by
  design.
- **A remote dev preview needs a config change.** `allowedDevOrigins` is absent by
  owner decision, so `next dev` only hydrates at `localhost`; a preview from
  another machine or a tunnel must add the setting back. A production build is
  unaffected and is what was used for every measurement in this run.
