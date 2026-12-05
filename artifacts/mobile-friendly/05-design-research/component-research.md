<content>
<!-- mf:status=DONE -->
# Component research

Per-component research findings for the six components this run changes. Each
section states what the sources say, what the code does today, and the resulting
decision.

## `Button` — touch target sizing

**What R2 (WCAG 2.5.8) says:** the AA floor is **24 × 24 CSS px**, with five
exceptions (Spacing, Equivalent, Inline, User Agent Control, Essential). The
44 × 44 figure belongs to **2.5.5 Target Size (Enhanced)**, which is AAA.

**What R7 (Apple HIG) says:** 44 × 44 pt on iOS/iPadOS; and — the part that
changes the approach — "Consider spacing between controls as important as size …
about 12 points of padding around elements that include a bezel."

**What the code does:** `sm` 32px, `default` 36px, `lg` 40px, `icon` 36px.
Header controls separated by `gap-2` (8px).

**Assessment:**

| Control | Size | 2.5.8 AA (24) | 2.5.5 AAA / HIG (44) |
|---|---|---|---|
| `icon` buttons | 36 × 36 | pass | fail |
| `sm` buttons | 32px tall | pass | fail |
| `default` | 36px tall | pass | fail |
| `lg` | 40px tall | pass | fail |
| footer links | 16px tall | **fail** (unless Inline) | fail |
| copy-code | 28 × 28 | pass (borderline) | fail |

**Decision:** raise hit areas to ≥ 44 at touch/coarse-pointer widths; do not
change fine-pointer rendering. Also raise the header's `gap-2` → `gap-3` (12px),
directly following R7's spacing counsel, because enlarging targets while leaving
8px between them does not reduce mis-taps.

**Rejected alternative:** making every control 44px everywhere. That would grow
the desktop header from 36px controls to 44px inside a 56px bar — visible desktop
change, forbidden by the regression contract, for a pointer class that does not
need it.

## `site-header` — height, and active state

**What the code does:** `sticky top-0 z-40`, inner bar `h-14`, `md:flex` nav,
active link distinguished by `text-foreground` vs `text-muted-foreground`, no
`aria-current`.

**What R4 (MDN aria-current) says:** when a group member is styled differently to
show it is current, `aria-current` should expose it; "Only mark one element in a
set"; absent / empty / `"false"` are **not exposed**.

**Assessment:**

- The height defect is not a design question: `h-14` is declared and simply did
  not compile. Restoring it is a build fix (R1).
- The active state is a genuine R4 violation. Measured: all four header links
  render `aria-current: null`, so the styled-differently state is invisible to
  AT.
- The visual cue is colour-only, which also fails 1.4.1 (Use of Color).

**Decision:** add `aria-current="page"` to exactly the active link, `undefined`
for the others; add a non-colour cue (border or weight). Follow
`docs-sidebar.tsx:57`, which already implements R4 correctly.

## `mobile-nav` — drawer width and link height

**What the code does:** `w-72 max-w-[85vw]` (primary) and `w-80 max-w-[90vw]`
(docs), links at `py-2.5` (24px measured), `useEffect(() => setOpen(false),
[pathname])` to close on navigation.

**Research relevant here:**

- R1 explains why the widths do not compile, and additionally why the
  `tailwind-merge` deletion of `w-3/4` matters: the fallback that *would* have
  given 75% of the viewport was removed by class merging.
- R7 argues drawer links also need 44px rows and adequate spacing.

**Assessment:** width is a build fix. Link height is a genuine touch issue: 24px
rows in a vertical list are the classic mis-tap case, and unlike inline prose
links they do **not** qualify for 2.5.8's Inline exception — a navigation list is
not a sentence.

**Decision:** widths compile once tracked (verify, don't edit). Raise link rows to
≥ 44px. Keep close-on-navigate behaviour; change its implementation if the lint
rule demands, but never remove the behaviour.

## `doc-search-dialog` — overlay containment

**What the code does:** `CommandList` with `max-h-[400px]` (uncompiled), Radix
`Dialog`/`CommandDialog` providing focus trap, Escape, backdrop dismissal and
auto-focus into the input.

**What R8 (Radix Dialog) says:** focus is automatically trapped, a title is
announced on open, and `onOpenAutoFocus`/`onCloseAutoFocus` exist. Behaviour is
handled.

**What R5/R6 say about units:** `vh` equals the *large* viewport; mobile browser
chrome makes `100vh` taller than what is visible. `dvh` tracks the dynamic
viewport. MDN warns that `dvh` content can resize while scrolling — acceptable for
a brief modal, unacceptable for page layout.

**Assessment:** the failure is purely geometric. Measured: dialog 962px in an
812px viewport, input at `y = −74.5`. Radix is doing its job — it centred a
962px dialog in 812px, which is `top = −75` by arithmetic — and its auto-focus
puts the caret in an off-screen field, which is *worse* than not focusing.

**Decision:** two layers of containment, because one is what failed:
1. `max-h-[400px]` compiles again (comfortable desktop height).
2. The dialog gets a `dvh`-based cap so it cannot exceed the visible viewport even
   if the list is unbounded or browser chrome collapses.

Do **not** touch focus trapping, Escape, backdrop, or the `cmdk` behaviour — R8
confirms those are correct.

## `doc-copy-button`, `docs-sidebar`, `version-switcher`, `site-footer` — sizes

**What the code does:** copy control 28×28 (`size-8`, uncompiled), sidebar links
36px, version menu items 28px, footer links 16px.

**Research:** R7 (44×44, spacing), R2 (24px AA floor; footer links at 16px fail
unless the Inline exception applies — it does not, since the footer links are
standalone).

**Assessment:** four independent call-site size problems, all pointing the same
way. The copy control at 28×28 is the smallest interactive element on the site
and is used *while reading* — a context where precision tapping is least welcome.

**Decision:** raise each at its call site (not by fragmenting the primitives):
copy control to `size-11`, menu items to ≥ 44px rows, sidebar links to ≥ 44px,
footer links padded to a 44px row.

Note that `version-switcher`'s `w-64` and `size-3.5` are also uncompiled — the
menu currently sizes to content at 264px, coincidentally close to the intended
256px, which is why it *looked* correct. Restoring compilation corrects it
properly.

## `globals.css` — the source declaration and the motion rule

**What the code does:** `@import "tailwindcss";` and nothing else — no `@source`,
no reduced-motion rule.

**What R1 says:** the exact remedy for gitignored source is `@source <path>`,
relative to the stylesheet; `@source not` excludes; `source(none)` disables auto
detection entirely.

**What R3 says:** honouring `prefers-reduced-motion` is a conforming solution for
non-essential interaction-triggered animation, and its own example is precisely
"transitions that support the reduce motion preference".

**Decision:**
- Add `@source "../../components/site";` — relative to `src/app/globals.css`.
  Keep automatic detection on (do **not** use `source(none)`), so the rest of the
  app continues to be scanned automatically.
- Add one reduced-motion rule that preserves opacity and drops transform.

## Cross-component conclusions

1. **The research validates the "restore, then raise" split.** R1 explains the
   build defect precisely and prescribes the fix; R2/R7/R3/R4 address genuine
   improvements. They are different kinds of change and should be separate
   commits.
2. **R2 changes the severity story.** Because the AA floor is 24px, most sub-44px
   controls are *not* WCAG AA failures. This run therefore classifies the touch
   work as P1/High rather than P0, and says so explicitly rather than
   overstating the case.
3. **R7 changes the fix shape.** Spacing counts as much as size, so enlarging
   controls without increasing the 8px header gap would fix the metric and not
   the problem.
4. **R8 bounds the search work.** Radix already handles behaviour; touching it
   would add risk to the highest-harm finding for no benefit.
5. **R5/R6 justify one new unit.** `dvh` is used in exactly one place, for the
   reason those sources give, with the trade-off they warn about accepted because
   the target is a modal.
