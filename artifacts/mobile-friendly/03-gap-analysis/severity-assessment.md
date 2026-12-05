<!-- mf:status=DONE -->
# Severity assessment

Severity for each gap, with the reasoning that produced it and the regression
surface any fix must protect.

## Assessment method

Four questions per gap, in order. The first "yes" sets a floor.

1. **Does it block a workflow for a real user?** → Critical
2. **Does it materially degrade every workflow?** → High
3. **Does it cause real friction or exclude a user group?** → Medium
4. **Is it cosmetic or tooling-only?** → Low

Then two modifiers: **blast radius** (how many routes/viewports) and
**reversibility** (how hard to fix once shipped).

## Severity table

| ID | Gap | Class | Blocks workflow | Blast radius | Reversibility | Confidence |
|---|---|---|---|---|---|---|
| GAP-001 | Site shell untracked | **Critical** | yes (build) | all routes, all builds | easy to fix, catastrophic if not | High |
| GAP-002 | Inert layout geometry | **Critical** | yes (drawers, search) | all routes × all viewports | easy | High |
| GAP-003 | Search blocked on touch | **Critical** | yes (search) | all routes on phones/tablets | easy | High |
| GAP-004 | Touch targets < 44px | **High** | no, degrades all | all routes × touch widths | moderate (many call sites) | High |
| GAP-005 | Reduced motion ignored | **Medium** | no | all overlays | easy | High |
| GAP-006 | Active nav state not exposed | **Medium** | no | header at ≥768px | easy | High |
| GAP-007 | Lint not usable | **Medium** | no | developer tooling | easy | High |

## Reasoning per gap

### GAP-001 — Critical

The only gap whose consequence is *total* rather than partial. The Netlify build
runs from a git checkout (`netlify.toml`, `base = "website"`), and 14 files the
application imports are absent from `HEAD`. The deployment works today only
because the files exist in this working tree.

Blast radius: every route on every viewport, plus CI, plus every future
contributor. Reversibility: trivial to fix (`git add`) and catastrophic to defer
— a single `git clean -xdf` loses the shell.

Severity is set by consequence-if-triggered, not by current visible breakage.
That is the correct call for a latent defect that also blocks every other fix.

### GAP-002 — Critical

Three symptoms:

- **Header 36px not 56px** — all 10 routes, all 8 viewports. Cosmetic-to-cramped.
- **Drawers ~136px not 272–320px** — blocks nothing, but the drawer is the *only*
  route to primary navigation on a phone, and it renders at 36% of the screen
  with 24px links and truncated labels.
- **Search overlay** — covered separately as GAP-003 because its harm is
  qualitatively different.

The Class is Critical because of the second and third symptoms, not the first.
If only the header were affected this would be Low.

### GAP-003 — Critical

The clearest defect in the run and the easiest to argue. On a 375×812 phone:

- tap search → dialog renders at `y = −75` to `y = 887`
- the input is at `y = −74.5`, wholly above the top edge
- the result list is 912px tall with `max-height: none`
- there is no focusable, visible control on screen

A touch user cannot enter the workflow. A keyboard user is unaffected, which is
why it survived: everyone who tested with a keyboard saw it work.

It is also an accessibility failure — the only interactive content is outside
the viewport, so neither touch nor switch access can reach it.

### GAP-004 — High, not Critical

Chosen deliberately. Nothing is *blocked*: every control is reachable and
activatable, and the workflows complete. What is degraded is reliability of
activation — 28×28 and 16px-high targets cause mis-taps, which is friction, not
exclusion.

Why High rather than Medium: it affects **every** route (13–153 instances per
page), it is worst on the device class this run serves, and 768px touch devices
get the smallest controls with no larger fallback. Why not Critical: no workflow
becomes impossible, and WCAG 2.5.8's 24px floor is met by most offenders (the
footer links at 16px and the 28×28 copy control are the genuine failures).

Reversibility is the weakest of any gap: the size scale is used by all 13
primitives, so a central change has wide impact and needs desktop verification.

### GAP-005 — Medium

Real, cheap, non-blocking. WCAG 2.3.3 is AAA and nothing depends on motion to
convey state, so no information is lost — the harm is discomfort for users with
vestibular sensitivity. Class is Medium because it excludes no one and blocks
nothing, but it is a genuine accessibility regression relative to platform
expectations.

Note this is the one gap where the fix is almost free (a `motion-reduce:`
variant or a media query), which argues for doing it rather than deferring it.

### GAP-006 — Medium

Affects a specific user group (screen-reader users) but does not block them —
they can still navigate, they just cannot tell where they are. Colour-only
signalling is a WCAG 1.4.1 failure for sighted users with low colour perception,
who see four identical-looking links.

Class Medium rather than Low because it is a WCAG failure, not a preference; and
rather than High because the information is available elsewhere on the page
(the page itself, the sidebar's `aria-current`).

### GAP-007 — Medium

Developer tooling, so no user is directly affected. Classed Medium rather than
Low because it disables a gate: `npm run lint` cannot distinguish new errors
from 5,644 pre-existing ones, so a contributor gets no signal and CI cannot
enforce it. It also masks 3 genuine pre-existing source errors and 2 unused
directives in files that are currently untracked (GAP-001), meaning nobody has
seen them.

## Regression surface — what must not change

Measured as correct at baseline. Any fix is judged against these.

| Property | Baseline measurement | Must remain |
|---|---|---|
| Horizontal overflow | 0 of 80 probes; `scrollWidth === innerWidth` | 0 |
| Reflow at 320px | no overflow, incl. dense reference page | no overflow |
| Body/heading type | prose 14px, `li` 16px, `h1` 24px→30px at ≥640px | unchanged |
| Input font size | 16px on all three contact fields | 16px (blocks iOS zoom) |
| Heading order | no skips on any route | no skips |
| Breakpoint handovers | `md` nav, `lg` sidebar, `xl` TOC — all correct | unchanged |
| Orientation reflow | correct, CSS-only | unchanged (no JS detection) |
| Nested doc slugs | `/docs/0.1.0/guides/scopes` at 320px | unchanged |
| Table wrapping | reference page wraps, no overflow | unchanged |
| Code containment | block code scrolls, inline code wraps | unchanged |
| Playground JSON | contained at 320px | unchanged |
| Desktop layout | `max-w-7xl` cap, three columns at `xl` | unchanged |
| Token values | light and dark OKLCH sets | unchanged |
| No hover/gesture-only feature | every control is a button with a label | unchanged |
| Focus visibility | 3px `focus-visible` ring everywhere | unchanged |

The **one intended desktop change** is the header becoming 56px (GAP-002),
which also closes the 20px gap above the sticky docs asides. That is restoring
a declared value, not a redesign.

## Sequencing conclusion

GAP-001 → GAP-002/Critical symptoms → GAP-003 are one dependency chain and must
land together. GAP-004 is independent but touches the same components, so it is
sequenced after so the two changes are verified separately. GAP-005, GAP-006 and
GAP-007 are independent and low-risk.

This sequencing is carried into Phase 4.
