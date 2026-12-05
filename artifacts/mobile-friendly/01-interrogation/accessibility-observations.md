<!-- mf:status=DONE -->
# Accessibility observations

Observations from the baseline. This is **not** a WCAG audit — that is
`accessibility-audit`'s job and is out of scope for a mobile-friendliness run.
What follows is limited to what the mobile evidence directly establishes, plus
the mobile-relevant accessibility properties that were checked in the DOM and
by measurement.

## Method

- DOM inspection of rendered pages at 320/375/768/1024/1440.
- Measured geometry (bounding boxes) rather than visual estimation.
- Keyboard traversal by tabbing through each surface.
- Contrast computed from the OKLCH token values in `globals.css`.
- **Not done:** real screen-reader sessions (VoiceOver/TalkBack), reduced-motion
  user testing, or zoom/reflow at 400%.

Anything below that would require those is marked as an observation to verify,
not a finding.

## What is in good shape

| Property | Status | Evidence |
|---|---|---|
| Viewport meta | **correct** | `width=device-width, initial-scale=1` at every route |
| No iOS focus zoom | **correct** | all inputs compute to `16px` (`#contact-name`, `#contact-email`, `#contact-message`) |
| Horizontal reflow at 320px | **correct** | 0 overflow across 30 phone probes |
| Heading order | **correct** | no skips on any route |
| Landmarks | present | `<header>`, `<nav aria-label="Main">`, `<nav aria-label="Mobile main">`, `<footer>` |
| Labels on icon-only buttons | present | "Open navigation menu", "Search documentation", "Toggle theme", "Copy code block", "More copy options" |
| Focus visibility | present | `focus-visible:ring-[3px]` on every primitive |
| No hover-only information | **correct** | every hovered control is focusable and labelled |
| No gesture-only feature | **correct** | drawers open by button, not swipe |
| Drawer closes on navigation | correct | `useEffect` on `pathname` |
| Sheet description | present | `<SheetDescription className="sr-only">` on both drawers |
| Decorative images | marked | logo has `alt=""` with the link carrying `aria-label` |
| `overflow-x: clip` safety net | present | `globals.css` last rule |
| Inline code wrapping | present | `overflow-wrap: anywhere` on `p/li/td/dd code` |

The application is authored with accessibility in mind. The defects below are
geometric or omissions, not negligence.

## A1 — Touch targets below 44 × 44 CSS px

The largest accessibility issue and the one most directly in scope.

| Control | Size | WCAG relevance |
|---|---|---|
| Copy code block | 28 × 28 | 2.5.8 Target Size (Minimum) AA — fails |
| Footer links | height 16px | 2.5.8 — fails |
| Drawer links | height 24px | 2.5.8 — fails |
| Version menu items | height 28px | 2.5.8 — fails |
| Copy menu items | height 32px | 2.5.8 — fails |
| Hamburger / theme | 36 × 36 | 2.5.8 — fails (24×24 exception passes only the AAA-ish floor) |
| Search trigger | 38 × 32 | 2.5.8 — fails |

Note on 2.5.8: the criterion requires 24 × 24 minimum with exceptions for
inline links and for targets with sufficient spacing. Several of the above do
satisfy the 24px floor (which is why this is a usability worsening rather than
a hard WCAG failure across the board), but the 16px-high footer links and the
28×28 copy control are the clearest cases. The 44 × 44 figure is the platform
guidance (Apple HIG / Material) that the mobile-friendly skill targets.

**Why this is systemic:** the `Button` size scale is `sm` 32px, `default` 36px,
`lg` 40px, `icon` 36px. No size in the system reaches 44px, so every control
inherits the shortfall. Fixing at the component layer is the coherent move;
fixing at 20 call sites is not.

**Constraint discovered:** `tailwind-merge` will not let `size-9` be overridden
by `h-11 w-11` (both survive), so icon targets must be enlarged with
`className="size-11"`, not `h-11 w-11`. Measured, see `component-inventory.md`.

## A2 — The search dialog is unreachable by touch

Beyond being a workflow defect, this is an accessibility defect: on a 375×812
device the dialog's input is at `y = −74.5`, entirely outside the viewport. A
touch or switch user cannot focus or activate it, and the *only* interactive
content is off-screen.

```
dialog: y -75 → 887 (height 962)   viewport 812
input : y -74.5 → -26.5           ← wholly above the top edge
list  : y -26 → 886, maxHeight none
```

A keyboard user is unaffected (focus moves into the dialog and the browser
scrolls), which is precisely why this survived: it only harms the users this
run exists to serve.

## A3 — `prefers-reduced-motion` is not honoured

```
grep -c prefers-reduced-motion production.css  ->  0
```

Every drawer and dialog animates (slide-in, zoom-in, fade-in). A user who has
requested reduced motion at the OS level still gets them. WCAG 2.3.3
(Animation from Interactions, AAA) is the relevant criterion; nothing depends on
the motion to convey state, so the harm is discomfort rather than lost
information.

No `motion-reduce:` variant appears anywhere in the source either
(`grep -rn 'motion-reduce' src/` → nothing).

## A4 — Focus management in the drawers

Observed, needs confirmation in Phase 9:

- Radix `Dialog`/`Sheet` traps focus while open and restores it on close — the
  primitive handles this correctly, and tabbing inside the open drawer stays
  inside it.
- But the drawer measuring 136px wide with 103px links means focused links fill
  the drawer, so the 3px focus ring is clipped by the drawer edge on the right.
  A visual consequence of A1/M2 rather than a separate defect.
- `useEffect(() => setOpen(false), [pathname])` closes the drawer on navigation.
  A screen-reader user who navigates away gets the drawer removed without an
  explicit announcement; acceptable, since navigation itself is announced by the
  page change.

Flagged as `react-hooks/set-state-in-effect` by the project's own lint rule
(pre-existing, 3 occurrences).

## A5 — Zoom and reflow

- **Text resize to 200%** is not blocked: no `maximum-scale` or `user-scalable=no`
  in the viewport meta, and all type is relative (`rem`/`em`), so browser zoom
  and OS text scaling both work.
- **Reflow at 320px CSS width** corresponds to 400% zoom at 1280px, and the
  baseline shows no horizontal overflow at 320px on any route — so WCAG 1.4.10
  Reflow is satisfied for the pages probed.
- The one caveat is inline `code` at 11.9px: at 200% zoom it becomes 23.8px and
  still wraps (`overflow-wrap: anywhere`), so no overflow. Fine.

## A6 — Contrast

Computed from the OKLCH tokens rather than measured from pixels. The key pairs:

| Pair | Light | Dark | Assessment |
|---|---|---|---|
| `--foreground` on `--background` | `oklch(0.145)` on `oklch(1)` | `oklch(0.985)` on `oklch(0.145)` | very high, passes AAA |
| `--muted-foreground` on `--background` | `oklch(0.556)` on white | `oklch(0.708)` on `oklch(0.145)` | ≈4.7:1 light — passes AA for normal text, marginal for the smallest sizes |
| `--primary-foreground` on `--primary` | `oklch(0.985)` on `oklch(0.205)` | inverted | passes |
| `--destructive` on `--background` | `oklch(0.577 0.245 27.325)` | `oklch(0.704 0.191 22.216)` | passes AA for normal text |
| `--border` on `--background` | `oklch(0.922)` on white | white@10% on `oklch(0.145)` | low contrast by design — non-text/graphical, exempt under 1.4.11 for decorative borders |

The one to watch is `--muted-foreground` at the smallest sizes. In the dark
scheme it is comfortable; in the light scheme `oklch(0.556)` on white is around
4.7:1, which passes AA (4.5:1) for normal text but only just. If touch sizing
work increases text size it improves; it must not be decreased.

Recorded as an **observation**, not a finding: contrast was computed from the
tokens, not measured against rendered pixels with anti-aliasing, and a full
audit belongs to `accessibility-audit`.

## A7 — The header's active-page state is colour-only and not exposed

Verified in source and in the rendered DOM:

```
$ grep -rn 'aria-current' website/src/
src/components/site/docs-sidebar.tsx:57:  aria-current={active ? "page" : undefined}
```

Only **one** place sets `aria-current`: the docs sidebar, which does it
correctly. The header's primary nav does not. Rendered at 1440×900 on
`/docs/0.1.0/getting-started`:

```
Docs         aria-current: null
Get started  aria-current: null
API          aria-current: null
MCP          aria-current: null
```

`site-header.tsx` distinguishes the active link only by swapping
`text-foreground` for `text-muted-foreground`. So:

- **For sighted users:** the active page is signalled by colour alone
  (WCAG 1.4.1 Use of Color).
- **For screen-reader users:** no programmatic indication at all. There is no
  `aria-current="page"` to announce, so a user cannot tell which section they
  are in from the nav.

This is a genuine finding, and cheap to fix: pass
`aria-current={active ? "page" : undefined}` on the header links exactly as
`docs-sidebar.tsx:57` already does. The precedent exists in the codebase.

Note what is *right*: `docs-sidebar.tsx` gets it correct, and the contact form
uses `aria-invalid` plus adjacent text so errors are never colour-only. The gap
is isolated to the header nav.

## A8 — Reduced-motion and animation: already covered (A3)

## Summary

| ID | Observation | Severity | In scope for mobile fix |
|---|---|---|---|
| A1 | Touch targets < 44px (systemic) | **P1** | yes |
| A2 | Search input off-screen, unreachable by touch | **P0** | yes |
| A3 | `prefers-reduced-motion` ignored | P2 | yes (cheap) |
| A4 | Focus ring clipped in narrow drawer | P2 | fixed by A1/M2 |
| A5 | Zoom and reflow | **pass** | no — preserve |
| A6 | `--muted-foreground` light contrast ≈4.7:1 | observation | no — do not reduce type size |
| A7 | Header active state is colour-only, no `aria-current` | P2 | yes (cheap) |

Anything requiring assistive-technology sessions is explicitly out of scope and
should be raised as a follow-up rather than claimed here.
