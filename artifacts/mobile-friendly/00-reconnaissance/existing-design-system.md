<!-- mf:status=DONE -->
# Existing design system

The application has a coherent token-driven design system. This document
records what exists, because the mobile work has to extend it, not replace it.

## Token architecture

Tailwind 4 is configured **inside CSS**, not in a JavaScript config file.
`website/src/app/globals.css` is the whole design system:

```
@import "tailwindcss";
@import "tw-animate-css";
@custom-variant dark (&:is(.dark *));

@theme inline { ... }   /* Tailwind names -> CSS custom properties */
:root { ... }           /* light values, OKLCH */
.dark { ... }           /* dark values, OKLCH */
@layer base { ... }
```

There is no `tailwind.config.js` and no `@source` declaration. That is
significant for this run and is analysed in `baseline-test-results.md`: with
no explicit source list, Tailwind 4 falls back to automatic content detection,
which honours `.gitignore`.

## Colour

Two schemes, 33 semantic roles each, all in OKLCH. Nothing is a raw hex value
in a component; every colour arrives through a token.

| Role group | Tokens | Light | Dark |
|---|---|---|---|
| Surface | `--background` / `--foreground` | `oklch(1 0 0)` / `oklch(0.145 0 0)` | `oklch(0.145 0 0)` / `oklch(0.985 0 0)` |
| Card / popover | `--card`, `--popover` (+ `-foreground`) | white | `oklch(0.205 0 0)` |
| Interactive | `--primary` (+ `-foreground`) | `oklch(0.205 0 0)` | `oklch(0.922 0 0)` (inverted) |
| Subtle fills | `--secondary`, `--muted`, `--accent` | `oklch(0.97 0 0)` | `oklch(0.269 0 0)` |
| Muted text | `--muted-foreground` | `oklch(0.556 0 0)` | `oklch(0.708 0 0)` |
| Lines | `--border`, `--input` | `oklch(0.922 0 0)` | white at 10 % / 15 % |
| Focus | `--ring` | `oklch(0.708 0 0)` | `oklch(0.556 0 0)` |
| Danger | `--destructive` | `oklch(0.577 0.245 27.325)` | `oklch(0.704 0.191 22.216)` |
| Charts | `--chart-1` … `--chart-5` | 5 hues | 5 hues |
| Sidebar | `--sidebar`, `--sidebar-*` | 8 tokens | 8 tokens |

Source: `src/app/globals.css:47-120`.

The palette is neutral and near-achromatic for chrome, with colour reserved
for the destructive state and the chart series. The docs reader therefore
carries almost all of its hierarchy in type scale, spacing and borders rather
than colour — which is the right call for a long-form reading surface and is
preserved by every change proposed in this run.

## Typography

| Token | Value | Where it comes from |
|---|---|---|
| `--font-sans` | `--font-geist-sans` | `next/font` Geist Sans in `src/app/layout.tsx` |
| `--font-mono` | `--font-geist-mono` | `next/font` Geist Mono |

Geist ships as a variable font with `font-display: swap`, and the subsetting
is handled by `next/font`. The compiled CSS contains the `@font-face` blocks
with `unicode-range` for Cyrillic, Greek and Latin-Extended subsets, so the
whole family is available without a runtime request to Google.

There is **no type scale in the token layer**. Sizes are applied ad hoc with
Tailwind utilities (`text-sm`, `text-2xl`, `sm:text-5xl`, …). That is the
existing convention and this run works within it rather than introducing a
scale, because introducing one would restyle the desktop site.

Base text is `16px` on `html` and `body` (measured in the browser, see
`baseline-test-results.md`), which is what prevents iOS from zooming on input
focus. The contact form inputs also compute to `16px`.

## Spacing and radii

- Spacing is the default Tailwind 4 scale, driven by the
  `--spacing: 0.25rem` multiplier. No custom spacing tokens are declared.
- Radii are 4 tokens derived from one base:
  `--radius: 0.625rem` (10px), then `--radius-sm` = base − 4px (6px),
  `--radius-md` = base − 2px (8px), `--radius-lg` = base (10px),
  `--radius-xl` = base + 4px (14px).

## Elevation and motion

- Elevation is expressed as `shadow-xs`/`shadow-sm`/`shadow-md` utilities plus
  borders; there is no shadow token group.
- Motion comes from `tw-animate-css` (`zoom-in-95`, `fade-in-0`, Radix
  `data-[state=open]` transitions). Durations are library defaults.

## Component layer

13 primitives in `src/components/ui/`, shadcn/ui "new-york" style, Radix
underneath, all forwarding `className` through `cn()`:

| Primitive | Base | Responsive notes |
|---|---|---|
| `Button` | `cva` with 6 variants × 4 sizes | `default h-9`, `sm h-8`, `lg h-10`, `icon size-9` — **all under 44px** |
| `Card` | div composition | static |
| `Dialog` / `Sheet` | `@radix-ui/react-dialog` | overlay containment is the mobile risk |
| `Command` | `cmdk` | search surface |
| `DropdownMenu` | `@radix-ui/react-dropdown-menu` | item height is small |
| `ScrollArea` | `@radix-ui/react-scroll-area` | used by both drawers |
| `Input` / `Textarea` / `Label` | native + shadcn | 16px text |
| `Badge` | `cva` | static |
| `Toast` / `Toaster` | `@radix-ui/react-toast` | — |

## Interaction conventions

- Focus is shown with `focus-visible:ring-[3px]` and `outline-none`, one
  consistent ring across primitives.
- Disabled state is `disabled:pointer-events-none disabled:opacity-50`.
- Icons inherit pointer behaviour from their button
  (`[&_svg]:pointer-events-none`).
- Destructive styling is the only place colour carries meaning.

## Assessment for mobile work

Three structural facts shape everything this run can propose:

1. **The token layer is sound.** Colour, radii and type families are
   centralised and dark mode is complete. Nothing needs redesigning.
2. **The control sizes are desktop-sized.** The `Button` size scale tops out
   at `h-10` (40px) and the default is `h-9` (36px). Every smaller control in
   the header is built from these, so the sub-44px target sizes measured in
   the baseline are a property of the design system, not of individual
   screens. Fixing them at the call site would mean 20 one-off overrides;
   the coherent fix is a touch-target extension in the component layer.
3. **Responsive behaviour is expressed entirely in Tailwind variants at call
   sites** (`md:`, `lg:`, `sm:`), plus one `matchMedia` hook. There is no
   breakpoint token set and no container-query usage. The existing breakpoints
   (40rem/48rem/64rem/80rem/96rem) are the Tailwind defaults and are already
   used consistently, so this run extends that vocabulary rather than
   replacing it.
