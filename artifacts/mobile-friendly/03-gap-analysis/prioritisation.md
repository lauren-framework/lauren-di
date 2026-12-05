<!-- mf:status=DONE -->
# Prioritisation

The order work should happen in, with the reasoning that produced the order and
the dependencies that constrain it. This is the bridge into Phase 4's proposals.

## The order

| Rank | Gap | Class | Depends on | Why here |
|---|---|---|---|---|
| 1 | GAP-001 | Critical | — | Nothing else can be committed until the files are tracked. Also unblocks GAP-002 for free. |
| 2 | GAP-002 + GAP-003 | Critical | GAP-001 | One root cause, three symptoms, one verification. Highest visible harm. |
| 3 | GAP-004 | High | GAP-002 | Touches the same components, so it must follow to keep the two changes attributable. |
| 4 | GAP-006 | Medium | GAP-002 | Edits `site-header.tsx`, which rank 2 rewrites. |
| 5 | GAP-005 | Medium | — | Independent, cheap, low-risk; can land any time after rank 2. |
| 6 | GAP-007 | Medium | GAP-001 | Editing lint config touches ignored files' warnings; trivial once tracked. |

## Reasoning

### Rank 1 — GAP-001 must be first, and not for the obvious reason

The obvious reason is that the repository is unbuildable from a clean clone. The
operational reason is stronger: **`git diff` cannot show changes to untracked
files, so any fix to the site shell would be invisible in review.** Fixing the
header, drawer or search dialog in an untracked directory produces no diff and
no test coverage — the work would be unverifiable and unmergeable in any process
that reviews diffs.

So GAP-001 is not merely "clean up the ignore file". It is the precondition that
makes the rest *reviewable*.

It also fixes GAP-002 by consequence: once the directory is tracked, Tailwind's
scanner includes it and every missing utility is emitted. That means rank 1 and
rank 2 are nearly the same commit — which is a feature, not a shortcut, because
it guarantees the CSS and the source can never disagree again.

### Rank 2 — GAP-002 + GAP-003 together, as one unit

These are one change with three symptoms. The reason to treat them as one is not
administrative:

**A partial fix is worse than no fix.** Fixing the header height but not the
drawer widths yields a 56px header with a 136px drawer — the page looks "fixed"
while the drawer remains broken, and the next person to look concludes the work
is done. Similarly, fixing the drawer without the search dialog leaves the
highest-harm symptom in place.

Because all three come from one cause, one change addresses all three, and one
verification proves all three. That is the natural unit.

### Rank 3 — GAP-004 after, not with

Touch targets touch `site-header.tsx`, `mobile-nav.tsx`, `docs-sidebar.tsx`,
`site-footer.tsx`, `doc-copy-button.tsx` and `ui/button.tsx` — heavy overlap with
rank 2.

The reason to sequence rather than bundle: **attribution**. If the header height,
drawer width and control sizes all change in one commit and something regresses,
there is no way to tell which change did it. Sequencing gives each change its own
before/after measurement against the same harness, which is the whole point of
having built one.

Secondary reason: GAP-004 requires a decision about *where* to fix it (scale vs
call sites), which deserves its own review rather than being smuggled in.

### Rank 4 — GAP-006 after rank 2, because they edit the same lines

`site-header.tsx` is rewritten by rank 2 (its classes are the ones missing) and
touched again by GAP-006 (add `aria-current`). Doing GAP-006 first would create a
conflict for no benefit.

### Rank 5 — GAP-005 is independent and cheap

A `motion-reduce:` variant on the sheet/dialog animations, or a media query in
`globals.css`. It shares no lines with anything else and cannot regress layout.

Its position at rank 5 rather than earlier is severity ordering, not dependency.
It would be defensible to do it in parallel.

### Rank 6 — GAP-007 last

Lowest user impact (no user sees it), and it becomes easier once GAP-001 is done
because the two `unused eslint-disable` warnings it currently reports live in
untracked files. Doing it last means the tooling is cleaned up against a
repository whose contents are already correct.

## What is deliberately *not* prioritised

| Candidate work | Why not |
|---|---|
| Raising the `md` breakpoint for touch devices | Would regress 768px laptops; the correct fix is bigger controls (GAP-004), not a different breakpoint |
| Adding a TOC column at `lg` | The prose column would drop to ~430px; the current `xl` threshold is correct |
| Adding JavaScript viewport detection | The CSS-only approach is why orientation reflow works with no stale state; replacing it would be a regression |
| Redesigning the drawer | The drawer is correctly designed; its classes are missing. Restoring them is the fix |
| Adding a component test runner | Out of scope for this run; noted as a follow-up rather than smuggled in |
| Fixing the 3 pre-existing `set-state-in-effect` errors | Real, but pre-existing and unrelated to mobile layout; recorded in GAP-007's scope rather than bundled |

## Verification pairing

Each rank gets a specific before/after measurement, using the harnesses already
built:

| Rank | Verified by | Pass condition |
|---|---|---|
| 1 | `git ls-tree -r HEAD \| grep -c 'components/site/'` | ≥ 14 |
| 1 | `git check-ignore website/src/components/site/` | no match |
| 2 | `geometry.mjs` | header `h === 56`; drawer `w` in 272–288 at 375px; dialog `h ≤ 812` |
| 2 | `interact.mjs` `probe-search-dialog-geometry` | input `top ≥ 0`, visible |
| 2 | `interact.mjs` drawer probes | drawer width ≥ 272 at 375px |
| 2 | `shoot.mjs` all 80 probes | still 0 horizontal overflow |
| 3 | `shoot.mjs` `smallTargets` | count drops materially; copy control ≥ 44 |
| 3 | desktop probes at 1440/1920 | layout unchanged except header height |
| 4 | rendered DOM | all four header links have `aria-current` where applicable |
| 5 | `grep -c prefers-reduced-motion prod.css` | ≥ 1 |
| 6 | `npx eslint src scripts` | no unused-directive warnings |

The Phase 9 test matrix will formalise these.

## Risk of doing nothing

| Gap | If deferred |
|---|---|
| GAP-001 | A `git clean`, fresh clone or CI checkout removes the entire site shell; the deployment becomes unreproducible |
| GAP-002/003 | Every phone user cannot search; every user sees a cramped header and a broken-looking drawer |
| GAP-004 | Continued mis-taps; widest reach, lowest individual harm |
| GAP-005/006/007 | Quality debt; no user is blocked |

## Summary

The Critical path is short and linear: **track the files, which compiles the
CSS, which fixes the header, drawers and search overlay.** Everything after that
is quality work with independent verification. The most important judgement in
this document is refusing to bundle the touch-target work into the same change —
not because it is unimportant (it is High) but because two simultaneous
geometry changes cannot be debugged.
