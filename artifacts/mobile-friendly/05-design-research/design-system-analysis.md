<!-- mf:status=DONE -->
# Design system analysis

Analysis of the application's existing design system against the research in
`reference-sources.md`, and the decision about what to change in it — which is
very little.

## Verdict up front

The design system is **sound and should be extended, not replaced.** Its token
layer is complete, its dark mode is fully specified, its component primitives are
consistent, and its focus treatment is uniform. The defects this run found are
not design-system defects; they are a build-configuration accident plus a
size-scale that was tuned for pointers.

Exactly three things change in the system:

1. **Control sizes** gain a touch-appropriate hit area (R7's 44 × 44, and R7's
   spacing counsel).
2. **Motion** becomes preference-aware (R3).
3. **Active-state signalling** stops being colour-only (R4).

Everything else is left alone, with reasons.

## Layer 1 — Tokens: no change

| Token group | Count | Assessment against research |
|---|---|---|
| Colour roles | 33, light + dark | Complete. OKLCH, semantic names, no raw hex in components. No change needed. |
| Radii | 4, from one base | Coherent; derived by ±4px from `--radius: 0.625rem`. No change. |
| Fonts | 2 (`--font-geist-sans`, `--font-geist-mono`) | Variable fonts via `next/font`, subsetted. No change. |
| Spacing | none declared (Tailwind default scale) | Not a defect. Adding one would restyle the desktop site, which is out of scope. |
| Type scale | none declared (ad-hoc utilities) | Same reasoning. The current convention is consistent enough and measured correct at every viewport. |

**Why no type scale is added**, despite it being the usual recommendation: the
reading experience was measured as correct (14px prose, 16px `li`, 24→30px `h1`,
no overflow at 320px). Introducing a scale would change measured-good typography
on a live site to satisfy a convention, which fails the "preserve identity"
requirement.

**One constraint discovered**: `--muted-foreground` in the light scheme is
`oklch(0.556)` on white, about 4.7:1. That passes AA for normal text but only
just. Consequence: the touch-target work must not reduce any type size. Recorded
as a guardrail rather than a change.

## Layer 2 — Primitives: one change

`src/components/ui/` holds 13 shadcn/Radix primitives. Twelve are fine. One needs
work.

### `Button` — the size scale is the source of MF-006

```
default: "h-9 px-4 py-2"        → 36px
sm:      "h-8 gap-1.5 px-3"     → 32px
lg:      "h-10 rounded-md px-6" → 40px
icon:    "size-9"               → 36px
```

Against R2 (AA floor 24×24) these **pass**. Against R7 (44×44 on iOS) they **do
not**. And per R7, spacing matters as much as size: the header's control group
uses `gap-2` (8px), well under R7's "about 12 points of padding around elements
that include a bezel".

So the design-system change is:

- Raise the **hit area** to ≥ 44 × 44 at touch widths / coarse pointers.
- Increase inter-control spacing in the header from `gap-2` to at least `gap-3`.
- Keep the **visual** size on fine-pointer devices so the desktop regression
  contract holds.

This is an extension of the existing `cva` scale, not a replacement. The variants
and their names stay identical, so no call site breaks and nothing needs renaming.

**Measured constraint**: `tailwind-merge` will not let `h-11 w-11` override
`size-9` (both survive); `size-11` does override it correctly. So any icon-button
enlargement must use `size-*`, not `h-*`/`w-*`. Verified in Phase 1 with the
project's own `tailwind-merge`.

### The other twelve — no change

`Card`, `Dialog`, `Sheet`, `Command`, `DropdownMenu`, `ScrollArea`, `Input`,
`Textarea`, `Label`, `Badge`, `Toast`, `Toaster`. Their sizing is driven by
callers or by `Button`; changing them individually would fragment the system.
`Input`/`Textarea` are measured at 16px font, which correctly prevents iOS focus
zoom — do not touch.

## Layer 3 — Composition: no change

The shell composes primitives into the header, drawers, sidebar, TOC, pager,
footer, form and playground. Not a single composition changes in this run. The
only edits are class names within existing compositions plus one added attribute
(`aria-current`).

This is worth stating plainly because it bounds the risk: **no component is
restructured, no prop is added or removed, no tree changes shape.**

## Layer 4 — Motion: one change

Motion comes from `tw-animate-css` plus Radix `data-[state]` transitions. R3 says
non-essential interaction-triggered motion must be disableable and that honouring
`prefers-reduced-motion` is a conforming solution.

Change: respect that media query, preserving opacity and dropping transform.

No motion is essential here — the open/closed state of a drawer is conveyed by the
panel's presence, not its travel — so the exception in R3 does not apply.

## Layer 5 — Accessibility signalling: one change

R4: when one element in a group is styled differently to show it is current,
`aria-current` should expose that. The header does the styling without the
attribute.

Change: add `aria-current="page"` to the active header link, exactly one, using
`undefined` for the rest — the pattern already correct in `docs-sidebar.tsx:57`.
Plus a non-colour visual cue, so the styling itself is not colour-only.

Note what R4 rules out: `aria-current="false"` (not exposed) and marking more than
one element. Both are easy mistakes here.

## What the research says *not* to do, that was tempting

| Tempting change | Why research/measurement forbids it |
|---|---|
| Introduce a type scale | Reading typography is measured correct; changing it would alter a good experience to satisfy a convention |
| Introduce container queries alongside breakpoints | Two competing systems; every current breakpoint is viewport-driven and correct |
| Replace the CSS-only breakpoints with the unused `useIsMobile` hook | R-adjacent: CSS is why orientation reflow has no stale state. Introducing JS viewport detection would be a regression |
| Add an in-app "reduce motion" toggle | R3 accepts honouring the UA/OS preference; an extra toggle is unnecessary surface |
| Fix all sub-44px controls to exactly 44 | Would grow the desktop header and footer visibly. R7's spacing counsel plus a touch-width hit area achieves the goal without moving desktop pixels |
| Rewrite the drawer/search components | Their structure is correct; only geometry is wrong. Restoring is lower-risk than rewriting |

## The `@source` decision

R1 documents that Tailwind skips `.gitignore`d files and offers `@source` to
register paths explicitly. Two candidate fixes:

1. **Anchor the ignore rule** (`site/` → `/site/`) so the directory is no longer
   ignored. Fixes tracking *and* compilation.
2. **Add `@source "../../components/site"`** so Tailwind scans it regardless.

**Both.** (1) is required because the files must be in version control — Netlify
builds from git. (2) is added because R1's mechanism is `.gitignore`-based, and a
future ignore-rule change (or a `.gitignore` in a subdirectory) would silently
reintroduce the defect. Defence in depth, using the mechanism Tailwind documents
for exactly this situation: "If you need to scan any files that Tailwind is
ignoring by default, you can explicitly register those sources."

Per R1 the path is **relative to the stylesheet**: `globals.css` is at
`src/app/`, so `../../components/site` resolves to `src/components/site`.

## Summary table

| Layer | Change? | What |
|---|---|---|
| Tokens (colour, radii, fonts, spacing, type) | **No** | measured correct; changing restyles desktop |
| Primitives | **Yes, one** | `Button` hit area + header `gap` |
| Compositions | **No** | no restructuring at all |
| Motion | **Yes, one** | honour `prefers-reduced-motion` |
| A11y signalling | **Yes, one** | `aria-current` + non-colour cue |
| Build config | **Yes, two** | anchor the ignore rule; add `@source` |

Three visual/behavioural changes and two configuration changes. The design system
survives intact.
