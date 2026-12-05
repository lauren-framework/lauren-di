<!-- mf:status=DONE -->
# Reference sources

Research conducted for this phase. Every claim in the Phase 5 documents traces to
one of these. Where a source is a specification or official documentation it is
cited directly; no claim rests on memory or on a model's assertion.

## Primary specifications and official docs

| # | Source | URL | Used for |
|---|---|---|---|
| R1 | Tailwind CSS — *Detecting classes in source files* | https://tailwindcss.com/docs/detecting-classes-in-source-files | the root cause: Tailwind skips `.gitignore`d files; `@source` syntax; `@source not`; `source(none)`; base-path behaviour |
| R2 | WCAG 2.2 — *2.5.8 Target Size (Minimum)*, Understanding | https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html | 24×24 CSS px floor, five exceptions, why 44 is not the normative AA number |
| R3 | WCAG 2.2 — *2.3.3 Animation from Interactions*, Understanding | https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html | non-essential interaction-triggered motion must be disableable; prefers-reduced-motion as a conforming solution |
| R4 | MDN — *ARIA: aria-current* | https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-current | `aria-current="page"` semantics; only one element per set; unset ≠ exposed |
| R5 | MDN — *CSS length / dynamic viewport units* | https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Values/length | `dvh` vs `vh` vs `svh`; `vh` equals `lvh` |
| R6 | web.dev — *The large, small, and dynamic viewport units* | https://web.dev/blog/viewport-units | why mobile browser chrome makes `100vh` the wrong unit for overlays |
| R7 | Apple — *Human Interface Guidelines: Accessibility* | https://developer.apple.com/design/human-interface-guidelines/accessibility | 44×44 pt on iOS/iPadOS; "spacing between controls is as important as size" |
| R8 | Radix Primitives — *Dialog* | https://www.radix-ui.com/primitives/docs/components/dialog | focus trap, `onOpenAutoFocus`, title/description requirements |

## Verbatim passages that carry the argument

### R1 — the root cause, in Tailwind's own words

> "Tailwind will scan every file in your project for class names, except in the
> following cases: Files that are in your `.gitignore` file …"
>
> "If you need to scan any files that Tailwind is ignoring by default, you can
> explicitly register those sources."
>
> "Use `@source` to explicitly register source paths relative to the stylesheet."

And on the syntax, including the variants that matter here:

```css
@import "tailwindcss";
@source "../node_modules/@acmecorp/ui-lib";   /* add a path */
@source not "../src/components/legacy";        /* exclude a path */
@import "tailwindcss" source("../src");        /* set a base path */
@import "tailwindcss" source(none); @source "../admin";  /* fully manual */
```

This is the authoritative confirmation of MF-002. The defect is not a Tailwind
bug or a misconfiguration — it is Tailwind doing exactly what it documents, on a
`.gitignore` pattern that unintentionally matches application source.

Note also the base-path rule: paths in `@source` are **relative to the
stylesheet**, not to the project root. `globals.css` lives at `src/app/`, so the
correct specifier is `@source "../../components/site"`.

### R2 — the target-size floor is 24, not 44

> "The size of the target for pointer inputs is at least 24 by 24 CSS pixels"

and, decisively for how this run classifies the problem:

> "While not normatively required, authors are encouraged to at least meet the
> minimum size requirement of the success criterion, regardless of spacing. For
> important links/controls, consider aiming for the stricter **2.5.5 Target Size
> (Enhanced)**."

2.5.5 Enhanced uses **44 × 44**. So the 44 figure this run targets is the AAA
threshold and the platform guideline, **not** the AA requirement. That distinction
is why **MF-006 is classified P1/High rather than P0/Critical**: the footers at
16px and the 28×28 copy control are genuine 2.5.8 failures, but most of the
sub-44px controls (36px icon buttons, 40px hero CTAs) pass AA. Claiming WCAG AA
failure across the board would have been overstating the evidence.

The five exceptions are also directly relevant: the **Inline** exception covers
prose links, so inline `<a>` elements inside markdown are correctly excluded from
the target-size work rather than being "fixed".

### R3 — reduced motion is a conformance obligation, not a preference

> "Motion animation triggered by interaction can be disabled, unless the
> animation is essential to the functionality or the information being conveyed."

and the conforming technique:

> "Take advantage of the reduce motion feature in the user agent or operating
> system."

with an example that matches this application exactly:

> "**Transitions that support the reduce motion preference.** A site includes a
> non-essential transition when loading new content. The transition is a
> page-flipping animation that respects the `prefers-reduced-motion` CSS media
> query. When the user enables the reduce motion preference, the page-flipping
> animation is turned off."

This establishes MF-007/ENH-005 as a conformance issue rather than a nicety, and
confirms that respecting the media query alone is sufficient — a custom in-app
toggle is *not* required.

### R4 — `aria-current` semantics

> "When you have a group of related elements … with one element in the group
> styled differently from the others to indicate to the sighted user that this is
> the current element within its group, the `aria-current` should be used to
> inform the assistive technology user what has been indicated via styling."
>
> "Only mark one element in a set of elements as current with `aria-current`."
>
> "If the attribute is not present, is an empty string, is present with no value,
> or is set to `aria-current="false"` it is not exposed to the user."

The first sentence describes MF-008 exactly: the header styles the active link
differently and does not expose it. The second gives the implementation rule —
exactly one link, and `undefined` (not `false`) for the rest, matching the
existing correct code at `docs-sidebar.tsx:57`. The third confirms that the
current `null` on all four links means the state is invisible to AT, not
"defaulted".

### R5 / R6 — `dvh` is the correct unit for the search overlay

MDN: "`vh` is equivalent to `lvh`, representing the viewport-percentage length
unit based on the large viewport size."

web.dev, on the failure mode: "When scrolling down these dynamic toolbars will
retract. In this state, elements sized to be `100vh` tall will cover the entire
viewport."

This is the justification for ENH-003 using `dvh` rather than `vh`: the defect
being fixed is an overlay taller than the visual viewport. `vh` equals the *large*
viewport, so an overlay sized or capped with `vh` is measured against a viewport
that is taller than what the user can actually see while the address bar is
expanded — reproducing the same class of bug the run is fixing.

MDN also notes the trade-off honestly: "using viewport-percentage units based on
the dynamic viewport size can cause the content to resize while a user is
scrolling a page." For a modal overlay that is acceptable (it is open briefly and
centred); it would not be acceptable for page layout, which is why LAY-3 keeps
`dvh` confined to the overlay.

### R7 — 44 is the platform number, and spacing counts too

> "iOS, iPadOS | 44x44 pt"
>
> "**Consider spacing between controls as important as size.** Include enough
> padding between elements to reduce the chance that someone taps the wrong
> control. In general, it works well to add about 12 points of padding around
> elements that include a bezel. For elements without a bezel, about 24 points of
> padding works well around the element's visible edges."

Two things follow. First, 44 × 44 is where the skill's guidance comes from and is
the right target for this application. Second — and this is the part a naive fix
misses — **spacing is as important as size.** Enlarging the hamburger to 44px
while leaving 4px to its neighbour does not solve the mis-tap problem. The header
control group (`ml-auto flex items-center gap-2` — an 8px gap) must be revisited
alongside the target sizes.

### R8 — what Radix already guarantees

Radix Dialog provides: "Focus is automatically trapped within modal", an
accessible title announced on open, and an optional description. It also exposes
`onOpenAutoFocus` / `onCloseAutoFocus`.

This matters for scoping: focus trapping, focus restoration, Escape handling and
backdrop dismissal are **already correct** and must not be reimplemented. The
search-dialog work (ENH-003) is purely about geometry — the dialog's height and
the input's visibility — not about behaviour. It also means the fix must not
break the auto-focus, because auto-focus into an off-screen input is part of why
the current state is so confusing.

## Research method and limitations

- Sources were fetched during this phase via a reader proxy
  (`https://r.jina.ai/<url>`) because direct browser access is not available in
  this environment. The URLs cited are the canonical upstream pages.
- Priority was given to **primary** sources (W3C, MDN, web.dev, Tailwind, Apple,
  Radix) over secondary tutorials, so the recommendations rest on specifications
  and vendor documentation rather than on blog consensus.
- No claim in this phase relies on a source about *this* codebase — those
  claims come from measurement, and are cited in the Phase 2/3 artefacts.
- What was **not** researched, deliberately: component-library comparisons (no
  new library will be adopted), visual-design trends, and anything requiring
  user testing.
