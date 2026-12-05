<!-- mf:status=DONE -->
# Evidence index

Maps every finding to the artefacts and sources that establish it. Every path is
relative to the repository root; every command was actually run.

## Artefacts by type

### Screenshots

| Path | Contents |
|---|---|
| `artifacts/mobile-friendly/00-reconnaissance/baseline-screenshots/` | 80 PNGs — 10 routes × 8 viewports, plus `probe-report.json` |
| `artifacts/mobile-friendly/01-interrogation/screenshots/` | 15 PNGs of interaction states (01A–01M) |

Named screenshots of record:

| File | Shows |
|---|---|
| `01-interrogation/screenshots/01B-hamburger-drawer.png` | the 136px primary drawer (MF-004) |
| `01-interrogation/screenshots/01C-docs-drawer.png` | the content-width docs drawer (MF-004) |
| `01-interrogation/screenshots/01D-docs-drawer-bottom.png` | docs drawer scrolled to the last link |
| `01-interrogation/screenshots/01E-search-dialog.png` | **the empty search dialog, input off-screen (MF-005)** |
| `01-interrogation/screenshots/01F-search-results.png` | the same dialog after typing, now usable |
| `01-interrogation/screenshots/01G-copy-menu.png` | copy dropdown positioning (MF-006) |
| `01-interrogation/screenshots/01H-version-menu.png` | version dropdown inside the viewport (MF-006) |
| `01-interrogation/screenshots/01I-contact-375.png` | contact form at 375px |
| `01-interrogation/screenshots/01J-keyboard-*.png` | three keyboard-simulation captures (finding withdrawn, W-1) |
| `01-interrogation/screenshots/01K-doc-scrolled.png` | sticky header while scrolled (MF-003) |
| `01-interrogation/screenshots/01L-anchor-landing.png` | anchor landing (probe missed selector; verified from source instead) |
| `01-interrogation/screenshots/01M-home-320.png` | the narrowest supported width |

### Machine-readable logs

| Path | Contents |
|---|---|
| `00-reconnaissance/baseline-screenshots/probe-report.json` | 80 probes: overflow, fonts, `smallTargets`, heading order |
| `01-interrogation/probe-log.json` | 20 interaction probes + `consoleErrors` |

### Harnesses (re-runnable)

| Path | Purpose |
|---|---|
| `artifacts/mobile-friendly/shoot.mjs` | 8-viewport screenshot + probe sweep |
| `artifacts/mobile-friendly/interact.mjs` | 20 real-touch interaction probes |
| `artifacts/mobile-friendly/geometry.mjs` | precise header/drawer/dialog geometry |
| `artifacts/mobile-friendly/verify.mjs` | focused verification of candidate findings |
| `artifacts/mobile-friendly/keyboard.mjs` | honest keyboard reachability test (retracted W-1) |

## Finding → evidence map

### MF-001 — `site/` removes the site shell from version control

| Kind | Reference |
|---|---|
| Source | `.gitignore:37` (`site/`) with its surrounding comment naming `nox -s docs` |
| Command | `git check-ignore -v website/src/components/site/site-header.tsx` → `.gitignore:37:site/` |
| Command | `git ls-tree -r --name-only HEAD \| grep -c 'website/src/components/site/'` → `0` |
| Command | `git ls-tree -r --name-only HEAD \| grep -c 'website/src/'` → `50` |
| Source | `netlify.toml` — `base = "website"`, so Netlify builds from a git checkout |

### MF-002 — Tailwind never compiles ignored-directory utilities

| Kind | Reference |
|---|---|
| Source | `website/src/app/globals.css:1` — `@import "tailwindcss";` with no `@source` |
| Artefact | `https://lauren-di.lauren-py.dev/_next/static/chunks/302df62twthr0.css` (58,332 bytes) |
| Command | `grep -c '\.h-14' production.css` → 0; `grep -rn 'h-14' website/src/` → `site-header.tsx` only |
| Command | `grep -c 'w-3\\/4' production.css` → 1 (proves the compiled fallback exists) |
| Log | absent/present utility tables in `00-reconnaissance/baseline-test-results.md` §7 |

### MF-003 — Header is 36px not 56px

| Kind | Reference |
|---|---|
| Screenshot | every PNG in `baseline-screenshots/` at any viewport |
| Log | `01-interrogation/probe-log.json` → `probe-sticky-header` (`headerH: 37`) |
| Harness | `node artifacts/mobile-friendly/geometry.mjs` → `headerInner` `h: 36` |
| Source | `site-header.tsx` — `"mx-auto flex h-14 max-w-7xl items-center gap-2 px-4 sm:gap-4 sm:px-6"` |

### MF-004 — Drawers are ~136px wide

| Kind | Reference |
|---|---|
| Screenshot | `01B-hamburger-drawer.png`, `01C-docs-drawer.png` |
| Log | `probe-log.json` → `probe-hamburger-drawer-box` (`width: 136.15625`) |
| Log | `probe-log.json` → `probe-docs-drawer-scroll` (`h: 756, scrollH: 826`) |
| Source | `mobile-nav.tsx` — `className="w-72 max-w-[85vw] gap-0"` and `"w-80 max-w-[90vw] gap-0"` |
| Source | `ui/sheet.tsx` — the `w-3/4` that `tailwind-merge` removes |
| Repro | `twMerge('inset-y-0 left-0 h-full w-3/4 border-r sm:max-w-sm', 'w-72 max-w-[85vw] gap-0')` |

### MF-005 — Search dialog taller than the screen, input off-screen

| Kind | Reference |
|---|---|
| Screenshot | `01E-search-dialog.png` (empty) vs `01F-search-results.png` (typed) |
| Log | `probe-log.json` → `probe-search-dialog-geometry` |
| Values | `dialog y-75 h962`, `input y-74.5`, `list h912 maxHeight "none"`, `viewportH 812` |
| Source | `doc-search-dialog.tsx` — `CommandList className="max-h-[400px]"` |
| Repro | `node artifacts/mobile-friendly/interact.mjs` |

### MF-006 — Touch targets below 44px

| Kind | Reference |
|---|---|
| Log | `probe-report.json` → `smallTargets[]` on all 80 probes |
| Aggregate | per-route table in `01-interrogation/mobile-interrogation.md` §M4 |
| Source | `ui/button.tsx` — `h-9`, `h-8`, `h-10`, `size-9` |
| Source | `site-footer.tsx`, `mobile-nav.tsx`, `docs-sidebar.tsx`, `version-switcher.tsx`, `doc-copy-button.tsx` |
| Repro | `node artifacts/mobile-friendly/shoot.mjs` |

### MF-007 — `prefers-reduced-motion` ignored

| Kind | Reference |
|---|---|
| Command | `grep -c prefers-reduced-motion production.css` → `0` |
| Command | `grep -rn 'motion-reduce' website/src/` → nothing |
| Command | `grep -c slide-in-from-left production.css` → `1` (animations do run) |
| Source | `ui/sheet.tsx`, `ui/dialog.tsx` state animations |

### MF-008 — Header active state is colour-only

| Kind | Reference |
|---|---|
| Command | `grep -rn 'aria-current' website/src/` → only `docs-sidebar.tsx:57` |
| Log | rendered DOM at 1440×900: all four header links `aria-current: null` |
| Source | `site-header.tsx` — conditional `text-foreground` / `text-muted-foreground` only |

### MF-009 — `npm run lint` lints build output

| Kind | Reference |
|---|---|
| Log | `npm run lint` → `5644 problems (322 errors, 5322 warnings)` |
| Log | `npx eslint src scripts` → `6 problems (3 errors, 3 warnings)` |
| Source | `package.json` → `"lint": "eslint ."` |

## Withdrawn observations → evidence

| ID | Established by | Verdict |
|---|---|---|
| W-1 keyboard/submit | `keyboard.mjs` transcript: `at-476-scrolled-max → submit 217–253, inView true` | **not a defect** |
| W-2 missing animations | `grep -c` on production CSS returns 1 for each animation utility | **not a defect** |
| W-3 dialog offset cause | arithmetic: `(812 − 962)/2 = −75`; drawer is `inset-y-0` | **explanation corrected** |

## Environment needed to reproduce everything

```bash
# Build and serve the production standalone server
cd website && npm run build
PORT=3320 node .next/standalone/server.js &

# Then, from the repository root:
node artifacts/mobile-friendly/shoot.mjs    http://localhost:3320
node artifacts/mobile-friendly/interact.mjs http://localhost:3320
node artifacts/mobile-friendly/geometry.mjs http://localhost:3320
node artifacts/mobile-friendly/keyboard.mjs http://localhost:3320
```

`playwright` and Chromium are already required by the project's own
`scripts/check-mobile.mjs`, so no new dependency is introduced.

## Evidence quality statement

- Every measurement in the findings was taken from a running production build
  (`.next/standalone`), not from dev mode.
- The stylesheet was audited from **production** (`lauren-di.lauren-py.dev`), so
  MF-002 cannot be dismissed as a local build artefact.
- Two claims made earlier in this run were re-tested and withdrawn (W-1, W-2);
  one explanation was corrected (W-3). The retractions are recorded rather than
  deleted, so the audit trail is honest.
- No finding rests on a single observation. Each has at least one measurement
  plus either a source reference or a re-runnable harness.
