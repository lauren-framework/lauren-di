<!-- mf:status=DONE -->
# Accessibility specification

The accessibility requirements this run must meet, and the ones it must not
break. Scoped to what the mobile evidence establishes — this is not a full WCAG
audit.

## Scope statement

This specification covers:

- the touch-target work (2.5.8 / 2.5.5),
- the reduced-motion work (2.3.3),
- the active-state work (1.4.1 / aria-current),
- the search-overlay reachability issue,
- and the preservation of everything already correct.

It does **not** claim conformance for the site. A full audit — including
screen-reader sessions, focus-order analysis across every flow, and a complete
contrast pass — belongs to `accessibility-audit` and is a follow-up.

## Current state against the relevant criteria

| Criterion | Level | Status today | Addressed by |
|---|---|---|---|
| 2.5.8 Target Size (Minimum) | AA | **partial fail** — footer links 16px, copy control 28×28 | ENH-004 |
| 2.5.5 Target Size (Enhanced) | AAA | fail — nothing reaches 44px | ENH-004 |
| 2.3.3 Animation from Interactions | AAA | **fail** — `prefers-reduced-motion` ignored | ENH-005 |
| 1.4.1 Use of Color | A | **fail** — active header link signalled by colour only | ENH-006 |
| 1.4.3 Contrast (Minimum) | AA | pass — `--muted-foreground` ≈4.7:1 light, higher in dark | guardrail only |
| 1.4.10 Reflow | AA | **pass** — no overflow at 320px on any route | preserve |
| 1.4.4 Resize Text | AA | **pass** — relative units, no `maximum-scale` | preserve |
| 2.4.7 Focus Visible | AA | **pass** — 3px ring on every primitive | preserve |
| 3.2.1 On Focus | A | **pass** — focus does not change context | preserve |
| 3.3.1 Error Identification | A | **pass** — errors as text + `aria-invalid` | preserve |
| 4.1.2 Name, Role, Value | A | **pass** — all icon buttons labelled | preserve |
| 2.1.1 Keyboard | A | **pass** — all controls reachable | preserve |
| 1.3.1 Info and Relationships | A | **pass** — landmarks, headings in order | preserve |

## A11Y-1 — Touch target sizing

**Criteria:** 2.5.8 (AA, 24×24), 2.5.5 (AAA, 44×44)
**Sources:** R2, R7
**Implements:** ENH-004

### Requirement

At touch widths / coarse pointers, every interactive target has a hit area of at
least 44 × 44 CSS px, except:

- **Inline** targets in prose (R2 exception) — markdown links stay as-is.
- **User Agent Control** — none apply here.

### Current failures

| Control | Size | 2.5.8 | 2.5.5 |
|---|---|---|---|
| Footer links | 16px high | fail | fail |
| Copy code control | 28 × 28 | pass (barely) | fail |
| Drawer links | 24px | pass (barely) | fail |
| Version menu items | 28px | pass (barely) | fail |
| Icon buttons | 36 × 36 | pass | fail |

### Acceptance

- No non-inline interactive element measures below 44 × 44 at 375px.
- Spacing between adjacent controls ≥ 12px in the header.
- Desktop (fine-pointer) geometry unchanged.

### How verified

`shoot.mjs` `smallTargets` per route; manual `getBoundingClientRect` on each
changed control; a screenshot showing the enlarged targets.

---

## A11Y-2 — Reduced motion

**Criterion:** 2.3.3 (AAA)
**Source:** R3
**Implements:** ENH-005

### Requirement

Interaction-triggered animation that is not essential must be disableable, and
honouring `prefers-reduced-motion` is a conforming solution.

### Current failure

`grep -c prefers-reduced-motion` on the production stylesheet → **0**. Every
drawer and dialog slides/zooms regardless of the user's OS preference.

### Is the motion essential?

No. Open/closed state is conveyed by presence, not travel. The R3 exception does
not apply.

### Acceptance

- At least one `prefers-reduced-motion: reduce` rule in the built stylesheet.
- With the feature emulated, drawers and dialogs appear without transform motion.
- Opacity change retained so the state change is still perceivable.
- No animation removed for users who have not set the preference.

### How verified

`grep -c prefers-reduced-motion` on the built CSS; a Chromium run with
DevTools' `prefers-reduced-motion: reduce` emulation, capturing the drawer open.

---

## A11Y-3 — Active state exposed, not colour-only

**Criteria:** 1.4.1 (A), plus the `aria-current` semantics in R4
**Implements:** ENH-006

### Requirement

When one link in a navigation set is styled differently to show it is current:

- the difference must not rely on colour alone (1.4.1), and
- the state must be exposed programmatically (`aria-current="page"`).

### Current failure

Measured at 1440×900 on `/docs/0.1.0/getting-started`:

```
Docs         aria-current: null   ← should be "page"
Get started  aria-current: null
API          aria-current: null
MCP          aria-current: null
```

The only signal is `text-foreground` vs `text-muted-foreground`.

### Acceptance

- Exactly one header nav link carries `aria-current="page"`; others carry no
  attribute (R4: `"false"` is not exposed).
- A non-colour cue distinguishes the active link (border or font weight).
- The state is derived from `usePathname()` — no new state introduced.

### How verified

Rendered DOM inspection; a grayscale screenshot confirming the active link is
still distinguishable.

**Note:** `docs-sidebar.tsx:57` already implements this correctly and is the
reference. Only the header changes.

---

## A11Y-4 — Overlay reachability

**Criteria:** 2.1.1 (Keyboard), 2.4.3 (Focus Order), and general operability
**Implements:** ENH-003

### Requirement

An open modal's interactive content must be reachable. Currently the search
dialog's input renders at `y = −74.5` in an 812px viewport — entirely outside the
visible area.

### Why this is an accessibility issue, not only a layout one

- A touch user cannot reach it (finger).
- A switch/voice user acting on visible controls cannot reach it.
- Radix auto-focuses the input, so the caret is in a field the user cannot see —
  worse than not focusing, because it hides the problem from keyboard testing.

### Acceptance

- Search input `top ≥ 0` and visible on open, at 320/375/430/768/1024.
- Dialog height ≤ viewport height.
- Focus trap, Escape, backdrop dismissal unchanged (R8 — already correct).
- Reducing-motion preference respected in the dialog's entrance (A11Y-2).

### How verified

`interact.mjs` geometry probes at five widths, with before/after screenshots.

---

## A11Y-5 — Focus visibility

**Criterion:** 2.4.7 (AA)

### Requirement

Every interactive element shows a visible focus indicator.

### Current state: PASS

A consistent `focus-visible:ring-[3px]` exists on every primitive. **Must not
regress.**

### At risk from this run

- Enlarging targets could clip the ring if the enlarged element is inside an
  `overflow-hidden` container. Verify at the narrowed drawer widths.
- The drawer at 288px must not clip a link's focus ring; at 136px it currently
  fills the drawer edge-to-edge, so this is a real check.

### Acceptance

Focus rings remain visible and unclipped on every changed control at 320px and
375px.

---

## A11Y-6 — Keyboard operability

**Criterion:** 2.1.1 (A)

### Current state: PASS

All controls are native buttons/links or Radix primitives with keyboard support.
**Must not regress.**

### At risk

- Deleting `use-mobile.ts` must not remove any keyboard-affecting behaviour (it
  has no importers, so it cannot).
- The `aria-current` addition is attribute-only.

### Acceptance

Full tab traversal of each surface still reaches every control in a logical
order, verified after the changes.

---

## A11Y-7 — Contrast

**Criterion:** 1.4.3 (AA)

### Current state: PASS, one to watch

| Pair | Ratio (approx) | Assessment |
|---|---|---|
| foreground / background | very high | pass AAA |
| muted-foreground / background (light) | ≈4.7:1 | pass AA, marginal |
| muted-foreground / background (dark) | higher | pass |
| primary-foreground / primary | high | pass |
| destructive / background | pass AA | pass |

### Guardrail, not a change

Computed from OKLCH tokens rather than measured from rendered pixels, so this is
an observation. The consequence for this run: **do not reduce any text size**,
because `--muted-foreground` at 4.7:1 has no headroom for smaller text under AA's
size-dependent threshold. The touch work increases sizes, which is the safe
direction.

A full contrast audit is a follow-up.

---

## A11Y-8 — Zoom and reflow

**Criteria:** 1.4.4 (AA), 1.4.10 (AA)

### Current state: PASS

- No `maximum-scale` or `user-scalable=no`.
- All type is relative (`rem`/`em`).
- No horizontal overflow at 320px on any of 30 phone probes — which is the 400%
  reflow test in practice.
- Inline code at 11.9px wraps at 200% (`overflow-wrap: anywhere`).

### Guardrail

The `dvh`-capped dialog must still reflow correctly at 320px. Verify.

---

## What this run does not claim

| Not claimed | Why |
|---|---|
| Full WCAG 2.2 AA conformance | Requires a complete audit; this run addressed specific criteria |
| Screen-reader compatibility verified by testing | No VoiceOver/TalkBack session was run |
| All 1.4.3 pairs measured from pixels | Computed from tokens |
| 1.4.11 Non-text Contrast audited | Borders are decorative by design; not audited |
| 2.2.x timing criteria | Nothing in the app is time-limited |
| AAA conformance beyond 2.5.5/2.3.3 | Only the criteria this run touches |

## Follow-up recommendations

1. Run a full `accessibility-audit` covering all Level AA criteria.
2. Conduct a screen-reader session on the docs reader and search flow.
3. Measure contrast from rendered pixels for the `--muted-foreground` pair.
4. Add axe-core or equivalent to the gate once a test runner is adopted.

## Acceptance summary

| ID | Criterion | Before | Target |
|---|---|---|---|
| A11Y-1 | 2.5.8 / 2.5.5 | partial fail | pass (non-inline) |
| A11Y-2 | 2.3.3 | fail | pass |
| A11Y-3 | 1.4.1 + aria-current | fail | pass |
| A11Y-4 | operability | fail | pass |
| A11Y-5 | 2.4.7 | pass | must not regress |
| A11Y-6 | 2.1.1 | pass | must not regress |
| A11Y-7 | 1.4.3 | pass (marginal) | guardrail: no smaller type |
| A11Y-8 | 1.4.4 / 1.4.10 | pass | must not regress |
