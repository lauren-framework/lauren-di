<!-- mf:status=DONE -->
# Workflow impact analysis

How each gap affects each of the ten workflows from
`01-interrogation/workflow-inventory.md`. This is where severity becomes
concrete: a gap that touches three workflows is worse than one that touches a
single screen, even at equal severity.

## Impact matrix

Legend: **■** blocked · **▲** degraded · **●** minor friction · **·** no effect

| Workflow | GAP-001 | GAP-002 | GAP-003 | GAP-004 | GAP-005 | GAP-006 | GAP-007 |
|---|---|---|---|---|---|---|---|
| W1 Find and read a doc | ■ | ▲ | · | ▲ | ● | ● | · |
| W2 Search the docs | ■ | ▲ | ■ | ▲ | · | · | · |
| W3 Use primary navigation | ■ | ▲ | · | ▲ | ● | ▲ | · |
| W4 Copy a code sample | ■ | ● | · | ▲ | · | · | · |
| W5 Switch doc version | ■ | · | · | ● | · | · | · |
| W6 Change theme | ■ | ● | · | ● | ● | ● | · |
| W7 Send a contact message | ■ | · | · | ● | · | · | · |
| W8 Validate form errors | ■ | · | · | ● | · | · | · |
| W9 Try the MCP playground | ■ | · | · | ● | · | · | · |
| W10 Recover from a bad URL | ■ | ● | · | ● | · | · | · |

GAP-001 blocks everything because it is a build/repository condition, not a
rendering one — if it triggers, no workflow runs at all.

## Per-workflow detail

### W1 — Find and read a documentation page

The primary workflow, and the most resilient.

- **GAP-003 does not apply.** Reading never requires the search overlay.
- **GAP-002 degrades** through the docs drawer: the "Browse documentation"
  trigger is 32px tall and the drawer it opens is content-width, so the tree is
  cramped. Step 3 of 6 is worsened; steps 1–2 and 4–6 are fine.
- **GAP-004 degrades** because the sidebar links are 240×36 and the drawer links
  103×24.
- The reading itself — prose, code, tables, nested slugs — is unaffected at every
  viewport.

**Recovery:** a user who cannot use the drawer can still reach docs via the home
CTA or the header "Docs" link at ≥768px. There is no width at which the docs are
unreachable.

### W2 — Search the documentation

The worst-affected workflow, and the only one with a hard block.

| Step | GAP-003 effect |
|---|---|
| 1 tap search | works (38×32 target — GAP-004 friction) |
| 2 see input | **blocked** — input at `y = −74.5` |
| 3 type query | impossible by touch |
| 4 see results | impossible in the empty state |
| 5 pick a result | only after a blind keystroke with a physical keyboard |

**Recovery:** none in-product for a touch user. They must dismiss and navigate
manually — which works, because W1 and W3 are intact. So search is *redundant*
rather than *sole*, which caps the real-world harm below "site unusable". It is
still Critical because search is the fastest path for the device class with the
least screen space.

### W3 — Use primary navigation

- **GAP-002 degrades** at the point of use: the drawer is 136px with 103px links,
  so "Get started" truncates and four links stack narrowly.
- **GAP-004 degrades** further: 24px-tall links.
- **GAP-006 degrades** on the active-state question at ≥768px, where the
  horizontal nav is shown and does not mark the current section.

**Recovery:** none needed — all four links remain reachable and tappable; the
workflow completes. This is why the drawer defect is "High harm within a
Critical gap" rather than workflow-blocking on its own.

### W4 — Copy a code sample

- **GAP-004 degrades** most sharply here: the copy control is 28×28, the smallest
  target on the site, and the copy menu items are 32px.
- **GAP-002 has minor effect** via the same `size-8` root cause.

**Recovery:** the control works; it is simply hard to hit. A user who misses taps
the code block instead (no action), which is the classic mis-tap path.

### W5 — Switch doc version

Largely unaffected. The version menu measures 264×136 at `left: 70` — inside the
viewport at every width. Only item height (28px) is a GAP-004 friction.

**Why this one escaped:** `version-switcher.tsx` is in `src/components/site/`, so
its utilities are affected too — and measurement confirms it. `w-64` and
`size-3.5` are **both absent** from the production stylesheet
(`grep -c '\.w-64[{,:]' prod.css` → 0). The menu therefore sizes to content,
which happens to land at **264px** — within 8px of the intended `w-64` (256px).
That coincidence is why the version menu *looks* correct while being governed by
the same defect.

This is the most instructive case in the run: **the defect's blast radius is
uneven, and in this instance it is invisible because content width approximates
the declared width.** It is exactly why testing a few screens and concluding
"looks fine" missed everything — the drawer was the same failure with a content
width (136px) that did *not* approximate 288px.

The trigger icons (`size-3.5`) are also unstyled as a result, rendering at their
intrinsic SVG size rather than 14px.

### W6 — Change theme

- GAP-004: 36×36 target.
- GAP-005: the theme toggle has no animation, but the menus it interacts with do.
- GAP-006: minor — theme choice is a preference, not navigation state.

### W7 — Send a contact message

**Effectively unaffected.** Inputs are 16px (no iOS zoom), the form scrolls, and
the submit button is reachable with 223px of clearance at a 476px visual
viewport. The only friction is the 36px submit button.

This workflow is the control case that proves the run is targeted: a form — the
classic mobile failure point — is the *best*-behaved surface in the application.

### W8 — Validate form errors

Unaffected beyond the submit button size. Errors render as adjacent text and set
`aria-invalid`, so no colour-only failure.

### W9 — Try the MCP playground

Unaffected. Long JSON stays inside its scroll container at 320px, which is the
hardest case. GAP-004 friction at the preset buttons only.

### W10 — Recover from a bad URL

- GAP-002: the cramped header on the not-found page.
- GAP-004: 13 small targets — the fewest of any screen.

## Aggregate view

| Gap | Workflows blocked | Workflows degraded | Workflows with friction |
|---|---|---|---|
| GAP-001 | 10 (all) | — | — |
| GAP-002 | 0 | 3 | 4 |
| GAP-003 | 1 | — | — |
| GAP-004 | 0 | 3 | 7 |
| GAP-005 | 0 | 0 | 4 |
| GAP-006 | 0 | 1 | 2 |
| GAP-007 | 0 | 0 | 0 (tooling) |

## The two findings that matter most, in user terms

1. **A phone user cannot open search.** (GAP-003, one workflow, but it is the
   only hard block and it is invisible to keyboard testing.)
2. **The repository cannot be rebuilt, and no change to the site shell can be
   committed or reviewed.** (GAP-001, all workflows, latent.)

Everything else reduces the quality of a working site. These two reduce
availability — one to touch users, one to anyone who clones.

## What this means for Phase 4

- GAP-001 and GAP-002/GAP-003 must be presented as **one remediation with one
  verification**, because they form a chain and a partial fix is worse than none
  (header fixed, drawers still broken, looks "done").
- GAP-004 needs its own verification pass, because it touches the same files and
  a combined change cannot be attributed.
- GAP-005, GAP-006 and GAP-007 are separable and low-risk; they can be bundled
  or deferred without affecting the Critical path.
