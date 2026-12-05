<!-- mf:status=DONE -->
# P0/P1 revisit

Every P0 and P1 finding, revisited against the shipped build and classified
**verified fixed**, **deferred** or **open**. Measurements are from a production
build served at port 3330; the "before" column is the Phase 0 baseline.

The nine findings collapse into a smaller number of causes than their count
suggests, and that is the most useful thing to record: **five of the five P0s
share two root causes.** MF-001 (nothing tracked) and MF-002 (Tailwind skips
ignored paths) are two consequences of one unanchored `.gitignore` line, and
MF-003, MF-004 and MF-005 are three consequences of MF-002 — `h-14`, `w-72` and
`max-h-[400px]` simply never existed in the stylesheet.

| Finding | Severity | Before | After | Status |
|---|---|---|---|---|
| MF-001 | P0 | 0 of 14 shell files tracked | all 14 tracked | **verified fixed** |
| MF-002 | P0 | utilities for those files absent from CSS | present, and `@source` guards it | **verified fixed** |
| MF-003 | P0 | header 36px | header 57px (56 + 1px border) | **verified fixed** |
| MF-004 | P0 | drawer 136px | 272px @320, 288px @375+ | **verified fixed** |
| MF-005 | P0 | dialog off-screen in landscape (`top: -65`) | fits (`top: 16`, input on screen) | **verified fixed** |
| MF-006 | P1 | 1,274 sub-44px controls on touch | 234, all inline prose links | **verified fixed** |

## MF-001 — shell files not in version control

**Verified fixed.** `.gitignore` line 37 is now `/site/`, anchored to the
repository root. The mkdocs contract still holds: `git check-ignore site/index.html`
still reports `.gitignore:37:/site/`. The fourteen files are staged and a new
test (`test_the_website_shell_is_tracked`) pins them, so the regression cannot
return silently. `test_no_ignore_rule_hides_application_source` is the general
form: it walks every source root and fails if *any* shipped source file is
ignored, which catches the next unanchored pattern of any name.

Evidence that the defect was real, not theoretical: a clean clone could not
build the app. `netlify.toml` builds with `base = "website"` from a git
checkout, so the deployed site would have failed to build if the working copy
had ever been lost.

## MF-002 — Tailwind skips the ignored directory

**Verified fixed, and independently guarded.** Two changes, deliberately
belt-and-braces:

1. The directory is no longer ignored, so Tailwind's scanner reads it.
2. `@source "../components/site";` in `globals.css` names the directory
   explicitly, so the compiled CSS no longer depends on version-control state at
   all.

Measured, so the second is not cargo-culted: with Tailwind 4.3.5, `@source
"../components"` — the obvious spelling — does **not** bypass the exclusion; the
path must name the ignored directory literally. `../components/site/*` and
`../components/site/` also work. Registering the sibling directories (`app`,
`hooks`, `lib`) changes the output not at all, so it was not done.

The before/after screenshot pairs in `09-testing/screenshots` were produced from
two builds differing in exactly this directive, and all 41 pairs differ — the
directive is the visible cause.

## MF-003 — header height

**Verified fixed.** 36px → **57px** at all nine viewports, `position: sticky`.
The declared `h-14` is now in the stylesheet (`grep -c 'h-14'` on the built chunk
went 0 → 1). The gate asserts a band of 56–58px and was proved to fail at 37px
when `h-14` was removed from the header source.

## MF-004 — drawer width

**Verified fixed.** 136.156px → **272px at 320px** (clamped by `max-w-[85vw]`)
and **288px at 375/390/430** (`w-72`), full height. There was a second, subtler
layer here: `tailwind-merge` had been resolving the conflict between `w-3/4` and
`w-72` in favour of `w-72`, the class that did not exist — so the fallback
silently lost. Both classes compile now, and `w-72` wins as intended.

The gate asserts `min(288, round(viewport * 0.85))` ± 2px and was proved to fail
at 240/281/311 when the width classes were removed.

## MF-005 — search dialog taller than the screen

**Verified fixed.** In a 568x320 landscape viewport the panel opened at
`top: -65` with the input at `y = -64` — fully off-screen, with no on-screen
indication that anything had opened. Now: **288px tall, `top: 16`, input at
`y = 17`**, fully visible. Portrait is unchanged at 450px, which fits.

Two changes were needed and only one was obvious: `max-h-[400px]` had to compile
at all (MF-002), **and** a viewport-relative cap was needed, because a fixed
height taller than the viewport is necessarily half off-screen when centred. The
cap is `calc(100dvh - 2rem)`; `dvh` rather than `vh` so a collapsing mobile URL
bar cannot push the dialog back off-screen.

## MF-006 — touch targets

**Verified fixed to the letter of the standard, with one deliberate exception.**

| | Touch viewports | Mouse viewports |
|---|---|---|
| Before | 1,274 | 1,972 |
| After | **234** | **1,972** |

Every remaining sub-44px element on touch is an inline link inside prose, which
WCAG 2.5.8 exempts and which padding would break. Mouse geometry is **unchanged
to the element** — that is the entire point of `pointer-coarse:` rather than an
unconditional size change, and it was verified by measurement, not by reading
class names.

One measurement corrected a false claim: an early reading of
`tablet-touch 1024x768` reported 1 sub-44px control and looked like a miss. It is
the header's brand link (44x23 at that width, because the logo is the target, not
the row). At 375px it is 44x44.

## Findings that are P2 but were fixed anyway

Recorded here for completeness; they are outside the P0/P1 mandate.

| Finding | Before | After |
|---|---|---|
| MF-007 reduced motion | 0 occurrences in built CSS | one global block; 0.5s → 1e-05s, `transform: none` |
| MF-008 colour-only active state | no `aria-current` | `aria-current="page"` on Docs, exactly one element, `undefined` elsewhere |
| MF-009 lint noise | 5,638 problems (319 errors) | exit 0 |

## Nothing is deferred and nothing is open

All nine findings are closed. What remains undone is recorded in
`10-final-report/mobile-friendly-implementation-report.md` as *out of scope* or
*owner decision*, and it is a short list: safe-area insets, a skip-to-content
link, announcing search result counts, real-device testing, and the legal pages'
draft notice. None of them is a finding this run raised.
