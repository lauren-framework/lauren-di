<!-- mf:status=DONE -->
# Touch interaction specification

How the application responds to a finger: target sizes, spacing, gestures, and the
interaction states that matter on a touch device.

## Target sizes

### The standard applied

| Standard | Threshold | Applies to | Source |
|---|---|---|---|
| WCAG 2.2 AA (2.5.8) | 24 × 24 CSS px, with 5 exceptions | all pointer input | R2 |
| WCAG 2.2 AAA (2.5.5) | 44 × 44 CSS px | all pointer input | R2 |
| Apple HIG | 44 × 44 pt (iOS/iPadOS) | touch | R7 |

This run targets **44 × 44** at touch widths, because the application is
primarily read on phones and the platform guidance is 44. It is stated honestly
that this is the AAA/HIG threshold, **not** the AA requirement — most of the
current sub-44px controls pass AA at 24px.

### Per-control specification

| Control | Today | Target hit area | Visual size on desktop |
|---|---|---|---|
| Hamburger | 36 × 36 | 44 × 44 | unchanged (36) |
| Theme toggle | 36 × 36 | 44 × 44 | unchanged |
| Search trigger | 38 × 32 | 44 × 44 | unchanged |
| Header nav links | 32px tall | ≥ 44px | unchanged |
| Doc copy (inline) | 28 × 28 | 44 × 44 | unchanged |
| Doc copy (more) | 35 × 32 | 44px tall | unchanged |
| Copy menu items | 32px | 44px rows | menu rows may grow |
| Version trigger | 38px | 44px | unchanged |
| Version menu items | 28px | 44px rows | **grows** — a menu may be taller |
| Sidebar links | 36px | 44px rows | **grows** |
| Drawer links | 24px | 44px rows | **grows** |
| "Browse documentation" | 32px | 44px | unchanged |
| Footer links | 16px | 44px rows | **grows** |
| Form submit | 36px | 44px | unchanged |
| Hero CTAs | 40px | 44px | unchanged |

"Grows" is acceptable — those are list rows and menu items where extra height
costs nothing and genuinely helps. "Unchanged" columns are load-bearing: the
desktop regression contract forbids moving the header's visual geometry.

### Exempt targets

Per R2's **Inline** exception, links inside prose (`components/markdown.tsx`) are
**not** resized. A sentence with an embedded link cannot have 44px targets without
destroying the line rhythm, and R2 explicitly excludes this case. Recorded so it
is not mistaken for an omission.

## Spacing between targets

R7: "Consider spacing between controls as important as size." Measured gaps:

| Location | Today | Target |
|---|---|---|
| Header control group | `gap-2` = 8px | ≥ 12px |
| Header nav links | `gap-1` = 4px | ≥ 4px acceptable once each link is 44px tall (vertical separation comes from height) |
| Footer links | tight rows | ≥ 44px rows implies vertical separation |
| Drawer links | `gap-1` = 4px | ≥ 4px with 44px rows |

Enlarging the hamburger to 44px while leaving 8px to the search control would
satisfy a size metric and not the intent. The header gap therefore changes too.

## Interaction states

Every interactive element must define all of these; a touch device never produces
`hover`.

| State | Touch source | Requirement |
|---|---|---|
| default | — | legible, correct contrast |
| focus-visible | keyboard / switch | 3px ring, not clipped |
| active/pressed | finger down | some feedback (library default) |
| selected/current | route | `aria-current` where applicable |
| disabled | `disabled` | `opacity-50`, no pointer events |
| invalid | `aria-invalid` | destructive colour + adjacent text |

**Hover is never the only signal for anything.** Verified at baseline: every
hovered control is also focusable and labelled. This must hold after the changes.

## Gestures

### Supported

| Gesture | Where | Required? |
|---|---|---|
| Tap | everywhere | **yes — the only required input** |
| Scroll (drag) | document, drawers, code blocks, JSON | yes |
| Pinch zoom | browser-native | must remain enabled |

### Not used, deliberately

| Gesture | Why not |
|---|---|
| Swipe to open a drawer | A button exists and is labelled; a gesture would be an undiscoverable second path |
| Swipe between doc pages | The pager exists; a gesture would be invisible |
| Long-press for a menu | The copy control exposes its menu by tap |
| Drag to resize | No resizable panel |
| Pull to refresh | Browser-native behaviour, not overridden |

The rule: **no feature may depend on a gesture alone.** Measured true at
baseline; preserved.

### Scroll containment

Touch scrolling must not leak between nested scroll regions:

| Region | Behaviour |
|---|---|
| Document | scrolls vertically |
| Docs drawer inner | `min-h-0 flex-1 overflow-y-auto` — scrolls, does not chain to the page (Radix modal locks the page) |
| Search results | scrolls inside the dialog |
| Code blocks (`pre`) | scroll horizontally in their box |
| Playground JSON | scrolls in its box |
| Tables | wrap rather than scroll |

Radix's modal behaviour locks the background body scroll while a drawer or dialog
is open, which prevents the classic "the page scrolls behind the drawer" bug. It
must not be overridden.

## Feedback timing

| Interaction | Requirement |
|---|---|
| Tap acknowledgment | immediate (CSS `:active`), no waiting on network |
| Drawer open/close | animation ≤ 200ms (library default), respecting reduced motion |
| Search filtering | synchronous (`cmdk` local filter) — instant |
| Form submit | `sending` state exists in `contact-form.tsx` — keep it |
| Navigation | Next.js client transition; no custom spinner needed |

## Virtual keyboard

Measured behaviour (with the retraction recorded in Phase 1):

| Concern | Status |
|---|---|
| iOS focus zoom | **prevented** — all inputs compute to 16px |
| Submit reachability with keyboard up | **works** — 254px of document scroll, submit lands at 217–253 in a 476px viewport |
| Input covered by keyboard | the field is scrolled into view by the browser on focus |
| Layout shift | form is in normal flow, so it scrolls rather than being clipped |

No change required. The submit button only inherits the 44px treatment.

## Touch-specific risks introduced by this run

| Risk | Mitigation |
|---|---|
| Enlarging controls pushes header contents out of a 320px bar | Verify at 320px that the hamburger, wordmark, search and theme still fit; the wordmark may need to shrink, and it already has a `hidden sm:inline-flex` badge that helps |
| 44px drawer rows + 17 links = taller scroll | The drawer already scrolls (826 > 756); it will scroll more, which is fine |
| 44px footer rows lengthen the footer | Acceptable at the end of a document |
| A `dvh` cap resizing during scroll | Confined to a brief modal; noted trade-off in R5/R6 |
| Enlarged hit areas overlapping | R7's spacing counsel: raise the header gap to ≥ 12px |

## Verification protocol

For each control, at 320/375/430/768/1024:

1. Measure the rendered box (`getBoundingClientRect`).
2. Tap it with Playwright's `tap()` in a touch context — must activate.
3. Tap 20px outside the visible glyph, inside the hit area — must activate.
4. Tab to it — must show a focus ring.
5. Confirm it is not reachable only by hover.

The harness already records the first measurement (`shoot.mjs` →
`smallTargets`); steps 2–5 are added to `interact.mjs` for the changed controls.

## Summary table

| Concern | Before | After |
|---|---|---|
| Minimum touch target | 16px (footer) | ≥ 44px |
| Header control spacing | 8px | ≥ 12px |
| Required input modality | tap | tap (unchanged) |
| Gesture-only features | none | none |
| Hover-only features | none | none |
| Pinch zoom | enabled | enabled (must stay) |
| Keyboard-open submit | reachable | reachable |
| iOS focus zoom | prevented | prevented |
| Scroll chaining | prevented by modal lock | unchanged |
