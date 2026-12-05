# T-003 — Post-repair regression sweep (no application edits)

Task: rebuild the site after the `.gitignore` anchoring repair and re-run every
Phase 0 probe, so that the collateral effect of re-enabling all fourteen
`website/src/components/site/` component files to Tailwind's scanner is measured
**before** any further edit is made. This is the control run for the rest of the
implementation: anything that differs from here is caused by a later task, not by
the repair.

## What changed between the two runs

Only one thing: `.gitignore` line `site/` → `/site/`, which un-ignored
`website/src/components/site/`. No application source was edited. Verified by
`git status` — the working tree differs from the baseline commit only in
`.gitignore`, `tests/unit/test_gitignore_contract.py`, the newly *tracked* shell
components, and `artifacts/`.

## Method

```bash
cd website && npm run build                       # rebuilt CSS
PORT=3320 node .next/standalone/server.js         # serves the new build
node artifacts/mobile-friendly/shoot.mjs http://localhost:3320 \
     artifacts/mobile-friendly/t003-post-fix-screenshots
```

The first attempt at this task was invalid and was discarded: the old
`next-server` (pid 988522) was still bound to `:3320`, so the 80 probes ran
against the **pre-rebuild** CSS. Caught by noticing the served stylesheet hash
(`302df62twthr0.css`) did not exist in `.next/standalone` and returned 500. The
server was killed, restarted, and the probe run repeated; every number below is
from the run that served the rebuilt stylesheet.

## CSS: the previously missing utilities now compile

Production stylesheet grew 58,332 → 66,833 bytes. Every utility that the Phase 0
investigation proved absent is now present:

| Utility | Used by | Before | After |
|---|---|---|---|
| `h-14` | `site-header.tsx` | absent | present |
| `w-72`, `w-80` | `mobile-nav.tsx` | absent | present |
| `size-8` | icon buttons | absent | present |
| `max-h-[400px]` | `doc-search-dialog.tsx` | absent | present |
| `max-w-[85vw]`, `max-w-[90vw]` | drawers | absent | present |
| `w-64` | `version-switcher.tsx` | absent | present |
| `size-3.5` | `version-switcher.tsx` | absent | present |

## Geometry: MF-001 and MF-002 are resolved by the repair alone

| Metric | Baseline (broken) | After repair | Intended |
|---|---|---|---|
| Header height | 36px (37 with border) | **57px** | `h-14` = 56px + 1px border |
| Drawer width @320 | 136.156px | **272px** | `w-3/4` = 240px, `max-w-[85vw]` = 272px |
| Drawer width @375, @430 | 136.156px | **288px** | `w-72` = 288px |
| Drawer height | content-height | full viewport | full viewport |

Measured at all eight viewports; header is 57px and `position: sticky` everywhere.
Both findings were recorded as requiring implementation work in Gaps 2–7; they
turn out to be **symptoms of the tracking defect**, not layout defects of their
own.

## The 80-probe diff

| Signal | Baseline | After repair | Verdict |
|---|---|---|---|
| Horizontal overflow | 0 / 80 | **0 / 80** | no regression |
| `scrollWidth` / `innerWidth` | — | unchanged on all 80 | no regression |
| Heading order | clean | clean | no regression |
| Body font | 16px | 16px | no regression |
| iOS zoom (inputs <16px) | none | none | no regression |
| `fonts` sample | — | unchanged on all 80 | no regression |
| Pages with sub-12px text | 24 / 80 | 80 / 80 | **+10px text now visible** (below) |
| Sub-24px tap targets | 13–153 / page | **+3 per page at ≥768px** | **nav links now exist** (below) |

### Deltas, each explained

**(a) `tinyText` appears on all 80 probes, from 4 elements at 10px.**
`version-badge.tsx` (`v0.1.0` chip, `latest` chip) and `doc-search-dialog.tsx`
(`Ctrl K` kbd) use `text-[10px]`. These elements were **always in the DOM**; in
the baseline run they were unstyled zero-or-default-sized and fell outside the
probe's `px > 0 && px < 12` window inconsistently. They are visible now because
the components compile. This is a *pre-existing design choice now measurable*, not
a regression introduced by the repair — and at 10px it is genuinely too small on a
phone, so it is carried forward as work (T-016), not waved away.

**(b) `+3` sub-24px tap targets at every viewport ≥768px.**
The gain is entirely the desktop header nav (`Docs`, `Get started`, `API`, `MCP`)
and the full-width search trigger, which the baseline could not measure because
`site-header.tsx` had no utility classes applied. They are 32px tall, so they are
real touch-target findings at 768/1024 touch widths — already covered by
MF-003/ENH-005, whose target list grows rather than changes.

**(c) The `overflowing` field differs on 10 probes but overflow does not.**
An artefact of the probe recording up to six *candidate* nodes before comparing
against `innerWidth`; the authoritative `horizontalOverflow` flag is `false` on all
80. No page scrolls horizontally.

## Findings whose severity changes

- **MF-001 (header collapsed to 36px) — fixed by T-001.** No layout edit needed.
- **MF-002 (drawer 136px with no width utility) — fixed by T-001.** No layout edit
  needed.
- **MF-004 / MF-006 (version switcher and search dialog positioned oddly) — partly
  resolved.** The version menu now measures 256px as intended (was landing at
  264px by accident). The search dialog height problem survives: it is not
  addressed by compiling utilities and still needs T-006.
- **MF-003 (touch targets) — unaffected**, still needs T-007..T-013.
- **MF-007 (10px chip text) — now measurable**, folded into T-016.

## Regression verdict

**No regression.** Every field the probe measures is either identical to the
baseline or differs for a reason traced to a component becoming styled, with the
authoritative pass/fail signals (`horizontalOverflow`, `bodyFont`, `status`,
`scrollWidth`) unchanged on all 80 probes. Desktop is untouched: 768px and above
keep the same layout with the header and nav now correctly sized.

## Consequence for the plan

T-004 (`@source` in `globals.css`) becomes **more** important, not less: the fix
works only because the files are now committed. Tailwind's scanner honours
`.gitignore`, so a future contributor with a stale index, or a build from a
`git archive` that predates the commit, would silently reproduce the entire
original defect. T-004 makes the compiler's view of the shell components explicit
rather than dependent on version-control state.
