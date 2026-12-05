<!-- mf:status=DONE -->
# Gap register

One row per gap. Each cites the finding(s) that establish it, so no row rests on
an assumption. Classification: **Critical** blocks a workflow · **High**
significant degradation · **Medium** notable friction · **Low** minor ·
**Opportunity** an improvement rather than a defect.

| ID | Gap | Classification | Findings | Why this class |
|---|---|---|---|---|
| GAP-001 | The site shell is not in version control; a clean clone cannot build the app | Critical | MF-001 | Deployment and CI are one `git clean` away from total loss of the header, footer, drawers, search, sidebar, contact form and playground. No review of those files is possible today. |
| GAP-002 | Declared layout geometry is not the rendered geometry (three symptoms, one cause) | Critical | MF-002, MF-003, MF-004 | The design's own declarations are inert. Header 20px short on every page, drawers at 47% of intended width, search overlay unusable. |
| GAP-003 | Search cannot be entered with a finger on any phone | Critical | MF-005 | The most-used secondary workflow is blocked for touch users. Input renders at `y = −74.5` in an 812px viewport. |
| GAP-004 | Every interactive control is below the recommended touch target | High | MF-006 | 13–153 sub-44px targets per page; copy-code is 28×28 and footer links 16px high. Degrades every workflow rather than blocking one. |
| GAP-005 | Motion preferences are ignored | Medium | MF-007 | Real discomfort for users with vestibular sensitivity, but nothing depends on motion to convey state, so no information is lost. |
| GAP-006 | The header's active section is not exposed programmatically and is colour-only | Medium | MF-008 | Screen-reader users cannot determine their location in the primary nav; sighted users with low colour perception may miss it. Cheap to fix, and the correct pattern already exists in the codebase. |
| GAP-007 | The lint command cannot be used as a gate | Medium | MF-009 | 5,644 problems, almost all in generated build output. Masks 3 genuine pre-existing source errors. Tooling debt, not user-facing. |

## Coverage check — every finding is accounted for

| Finding | Gap | Class |
|---|---|---|
| MF-001 | GAP-001 | Critical |
| MF-002 | GAP-002 | Critical |
| MF-003 | GAP-002 | Critical |
| MF-004 | GAP-002 | Critical |
| MF-005 | GAP-003 | Critical |
| MF-006 | GAP-004 | High |
| MF-007 | GAP-005 | Medium |
| MF-008 | GAP-006 | Medium |
| MF-009 | GAP-007 | Medium |

No finding is unclassified and none is marked "not a gap".

## Why GAP-002 is one gap and not three

MF-002, MF-003 and MF-004 read as three findings because they have three visible
symptoms, but they have a single cause and a single fix. Splitting them into
three gaps would triple-count the work and invite a partial fix — which is
exactly the failure mode to avoid here, because fixing the header height without
the drawer widths would leave the drawer still broken while looking "done".

The dependency is worth stating for Phase 4:

- MF-001 (untracked files) **must** be fixed first or the other fixes cannot be
  committed at all.
- Fixing MF-001 alone fixes MF-002 by consequence, because Tailwind's scanner
  will then see the directory. No `@source` directive is strictly required.
- Adding an `@source` directive alone would fix MF-002 without MF-001, but would
  leave the repository unbuildable. It is defence in depth, not a substitute.

## What is explicitly *not* a gap

Recorded so Phase 4 does not propose work here.

| Area | Why not a gap |
|---|---|
| Horizontal overflow / reflow | 0 of 80 probes overflow, including 320px and the dense reference page |
| Reading typography | 14px prose, legal heading order, code wraps, tables wrap — measured on every route |
| Input focus zoom | all inputs compute to 16px, so iOS does not zoom |
| Breakpoint handovers | `md` and `lg` transitions are correct in both directions |
| Orientation reflow | CSS-only branching means rotation reflows correctly with no stale state |
| No-JS signalling | no feature requires hover or gesture; every control is a button with a label |
| MCP playground containment | long JSON stays in its scroll box at 320px |
| Nested doc slugs | `/docs/0.1.0/guides/scopes` renders correctly at 320px |
| Focus visibility | consistent 3px `focus-visible` ring on every primitive |

These are the properties the fix must preserve. They are listed again in
`03-gap-analysis/severity-assessment.md` §Regression surface.
