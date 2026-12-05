<!-- mf:status=DONE -->
# Interaction pattern research

Research on the interaction patterns this run's changes depend on: overlay
containment, drawer sizing, motion, and active-state signalling.

## Overlay containment on mobile

### The problem in this application

Measured at 375×812: the search dialog renders 962px tall, centred, so it spans
`y = −75` to `y = 887`. The input at `y = −74.5` is entirely above the viewport.
Radix is behaving correctly; the input's height is wrong.

### What the sources establish

**R5 (MDN):** "`vh` is equivalent to `lvh`, representing the viewport-percentage
length unit based on the large viewport size."

**R6 (web.dev):** "When scrolling down these dynamic toolbars will retract. In
this state, elements sized to be `100vh` tall will cover the entire viewport."
Large viewport = chrome retracted; small = chrome expanded; dynamic = whatever is
current.

### The pattern

An overlay must be bounded by what the user can actually see **right now**:

```css
max-height: calc(100dvh - 2rem);   /* dynamic viewport minus breathing room */
```

The consequence of `vh` instead: on a phone with the address bar expanded, the
visual viewport is ~90% of the large viewport, so a `100vh`-bounded overlay
extends below the visible area — and if it is vertically centred, it extends
**above** as well, which is the observed failure.

### Trade-off, stated honestly

MDN warns: "using viewport-percentage units based on the dynamic viewport size can
cause the content to resize while a user is scrolling a page. This can lead to
degradation of the user interface."

For the search overlay this is acceptable: it is open briefly, it is centred, and
it contains its own scroll region — the resize is not visible during reading. It
would **not** be acceptable for page layout, which is why `dvh` appears exactly
once in this run.

### Applied decision

Two-layer containment (both needed — the first is the one that failed):
1. `max-h-[400px]` on the result list, restored by compilation.
2. A `dvh`-based cap on the dialog itself, so the failure cannot recur through a
   different unbounded child.

### Rejected patterns

| Pattern | Why rejected |
|---|---|
| `position: fixed; inset: 0` dialog with internal scroll | Changes the visual identity from a centred command palette to a full-screen sheet |
| JS-measured `visualViewport.height` | Introduces runtime layout measurement; the CSS-only approach is the reason the app reflows correctly on rotation |
| `100svh` | Small viewport is the safe minimum but leaves a gap when chrome is retracted; `dvh` tracks reality |
| Reduce the list height only | Does not protect against an unbounded child other than the list |

## Drawer sizing

### What the code intends and does

`w-72 max-w-[85vw]` (primary), `w-80 max-w-[90vw]` (docs). Measured: 136.16px,
because all the width utilities in that directory fail to compile **and**
`tailwind-merge` deletes the `w-3/4` fallback that did compile.

### What the sources establish

**R1:** Tailwind skips `.gitignore`d files; `@source` registers a path explicitly.

### The pattern

A side drawer's width should be **declared and capped**:

- a fixed comfortable width (`w-72` = 288px),
- a viewport-relative maximum (`max-w-[85vw]`) so it never dominates a small
  screen,
- which together degrade gracefully: at 375px → 288px; at 320px → 272px.

That is exactly what the component declares. **The pattern is already right**;
the research only explains why it is not rendering.

### Applied decision

No markup change. Restore compilation; verify the measured width lands in
272–288px at 375px and 272px at 320px. Add a gate assertion so a regression is
caught by `check-mobile.mjs` rather than by eye.

### The class-merging lesson worth recording

`tailwind-merge` keeps the caller's class when two classes share a Tailwind
group. That is usually what you want. Here it meant the caller's *uncompiled*
`w-72` displaced the component's *compiled* `w-3/4`, so the element ended with no
width utility at all. The general lesson: **class merging cannot know whether a
class actually exists in the stylesheet.** Any future "why is this element
unstyled" investigation should check the built CSS, not just the DOM's
`className`.

## Motion and `prefers-reduced-motion`

### What the code does

Radix `data-[state=open]` transitions via `tw-animate-css`: slide, zoom, fade, at
library-default durations. `grep -c prefers-reduced-motion` on the built
stylesheet → **0**.

### What the sources establish

**R3 (WCAG 2.3.3):** "Motion animation triggered by interaction can be disabled,
unless the animation is essential to the functionality or the information being
conveyed." Conforming techniques include "Take advantage of the reduce motion
feature in the user agent or operating system," with the example "Transitions
that support the reduce motion preference … respects the `prefers-reduced-motion`
CSS media query."

### Is the motion essential here?

No. A drawer's open state is conveyed by the panel's presence; a dialog's by its
presence plus the focus trap. The travel is decorative. So the exception does not
apply and the preference must be honoured.

### The pattern

```css
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
    scroll-behavior: auto !important;
  }
}
```

or, more conservatively, neutralise transform while keeping opacity so the
appearance is still perceivable:

```css
@media (prefers-reduced-motion: reduce) {
  [data-state] { animation: none; transition: opacity 120ms linear; }
}
```

### Applied decision

The second shape — keep an opacity cue, drop transform. It respects the
preference while leaving a visible state change, which is friendlier than an
abrupt pop. One rule, in `globals.css`.

### Rejected patterns

| Pattern | Why rejected |
|---|---|
| In-app "reduce motion" toggle | R3 accepts the OS preference; an extra control is unnecessary surface and needs persistence |
| Removing animation entirely for everyone | Regresses the experience for the majority who have no preference |
| Per-component `motion-reduce:` variants | ~6 places to keep in sync; one global rule is less to maintain and cannot be forgotten on a new component |

## Active-state signalling

### What the code does

The header distinguishes the active link with `text-foreground` vs
`text-muted-foreground` and sets no `aria-current`. Verified: all four links
render `aria-current: null`.

### What the sources establish

**R4 (MDN aria-current):**

- "when one element in the group styled differently from the others to indicate
  to the sighted user that this is the current element … `aria-current` should be
  used to inform the assistive technology user"
- "Only mark one element in a set of elements as current"
- absent / empty / `"false"` are "not exposed to the user"

### The pattern

```tsx
aria-current={isActive ? "page" : undefined}
```

`undefined`, not `false` — both are unexposed, but `undefined` omits the attribute
entirely, which is cleaner in the DOM and matches the existing correct usage at
`docs-sidebar.tsx:57`.

Plus: the visual difference must not be colour alone (WCAG 1.4.1). A bottom
border or a weight change is sufficient and consistent with the "new-york" shadcn
identity.

### Applied decision

Add `aria-current="page"` on exactly the active link, `undefined` elsewhere, and
add a non-colour cue.

### Note on which nav this affects

Only the horizontal header nav (≥768px). The mobile drawer links are not
"current page in a set" in the same way — the drawer closes on navigation — and
`docs-sidebar.tsx` already handles the docs tree correctly. So this is a
header-only change.

## Touch target sizing

Covered in depth in `component-research.md`; the pattern-level points:

- **R2** sets the AA floor at 24×24, with an **Inline** exception that legitimately
  excludes prose links. This is why inline links in markdown are not "fixed".
- **R7** sets the platform target at 44×44 and insists "spacing between controls
  is as important as size".
- The pattern is therefore: **≥ 44px hit area, ≥ 12px separation, at touch
  widths**, without moving fine-pointer geometry.

### Rejected patterns

| Pattern | Why rejected |
|---|---|
| Invisible expanded hit area via `::before` | Works, but makes the target size untestable by measuring the element and is easy to leave inconsistent |
| Uniform 44px everywhere | Visible desktop change, forbidden by the regression contract |
| Enlarging only the worst offender (copy control) | Leaves 13–153 sub-44px targets per page |

## Summary of adopted patterns

| Concern | Pattern | Source |
|---|---|---|
| Overlay containment | `max-height: calc(100dvh - 2rem)` + internal scroll | R5, R6 |
| Drawer width | fixed width + viewport cap (already declared) | R1 |
| Reduced motion | one global media query, keep opacity, drop transform | R3 |
| Active state | `aria-current="page"` on exactly one + non-colour cue | R4 |
| Touch targets | ≥ 44px hit area at touch widths, ≥ 12px spacing | R2, R7 |
| Source scanning | `@source` relative to the stylesheet, auto-detection kept | R1 |
