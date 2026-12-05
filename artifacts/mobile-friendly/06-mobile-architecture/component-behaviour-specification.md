<!-- mf:status=DONE -->
# Component behaviour specification

Precise behaviour for each component this run changes: every state, at every
breakpoint, with the measured or target values. This is the specification the
implementation is written against.

## Conventions

- **Measured** = taken from the baseline harnesses.
- **Target** = what the implementation must produce, verified the same way.
- Sizes are CSS px. "Hit area" means the tappable box, which may exceed the
  visible glyph.

---

## `Button` (`src/components/ui/button.tsx`)

### States

| State | Trigger | Visual |
|---|---|---|
| default | — | variant background, `text-sm font-medium` |
| hover | pointer over (fine pointer only) | `hover:bg-*/90` |
| focus-visible | keyboard focus | `ring-[3px]` |
| active | press | unchanged |
| disabled | `disabled` | `opacity-50`, `pointer-events-none` |
| invalid | `aria-invalid` | destructive ring/border |

### Sizes

| Size | Visual height today | Hit area target (touch) | Notes |
|---|---|---|---|
| `sm` | 32px | ≥ 44px | header nav links |
| `default` | 36px | ≥ 44px | form submit |
| `lg` | 40px | ≥ 44px | hero CTAs |
| `icon` | 36 × 36 (`size-9`) | ≥ 44 × 44 (`size-11`) | hamburger, theme, search |

### Required invariants

1. Fine-pointer rendering is **unchanged** from baseline.
2. Icon sizes are overridden with `size-*`, never `h-*`/`w-*` — measured:
   `twMerge('size-9','h-11 w-11')` keeps both; `twMerge('size-9','size-11')`
   keeps only `size-11`.
3. Focus ring remains visible and unclipped.
4. No variant name changes (call sites depend on them).

### Verification

`shoot.mjs` → `smallTargets` for buttons at 375/768/1024; desktop probes at
1280/1440/1920 must show unchanged button geometry.

---

## `SiteHeader` (`src/components/site/site-header.tsx`)

### Layout

| Property | Measured | Target |
|---|---|---|
| Bar height | 36px (37 with border) | **56px** |
| Inner cap | `max-w-7xl` (1280px) | unchanged |
| Inner padding | `px-4 sm:px-6` | unchanged |
| Control gap | `gap-2` (8px) → `sm:gap-4` | ≥ 12px at all widths |
| Sticky | `sticky top-0 z-40` | unchanged |
| Backdrop | `bg-background/80` + `supports-[backdrop-filter]:bg-background/60` + `backdrop-blur` | unchanged |

### Contents by breakpoint

| Element | < 640 | 640–767 | ≥ 768 |
|---|---|---|---|
| Hamburger | visible | visible | hidden |
| Wordmark | visible | visible | visible |
| Version badge | hidden | `sm:inline-flex` | visible |
| Nav links | hidden | hidden | `md:flex` |
| Search | visible | visible | visible |
| Theme | visible | visible | visible |

### States

| State | Requirement |
|---|---|
| Default | 56px bar, contents vertically centred |
| Scrolled | stays sticky at `top: 0`, border visible |
| Active nav link | `aria-current="page"` + non-colour cue (border or weight) |
| Inactive nav link | `text-muted-foreground`, no `aria-current` attribute |
| Mobile (drawer open) | header remains behind the overlay (`z-40` < `z-50`) |

### Required invariants

- `aria-label="Open navigation menu"` on the hamburger, `"Search documentation"`
  on the search control, `"Toggle theme"` on the theme control.
- Brand link keeps `aria-label={`${SITE.name} home`}`; logo keeps `alt=""`.
- Exactly one nav link carries `aria-current` — MDN R4.
- Nav link targets ≥ 44px at touch widths.

### Verification

`geometry.mjs` → `headerInner.h === 56`; rendered DOM → one `aria-current`;
`shoot.mjs` → nav link heights.

---

## `MobileNav` — primary drawer (`mobile-nav.tsx`)

### Layout

| Property | Measured | Target |
|---|---|---|
| Width at 320px | ~136px | 272px (`85vw`) |
| Width at 375px | 136.16px | 288px (`w-72`) |
| Width at 430px | ~136px | 288px |
| Side | left (`inset-y-0`) | unchanged |
| Full height | 812px at 812 viewport | unchanged |
| Header padding | `p-4`, `gap-1.5` | unchanged |
| Link row height | 24px | ≥ 44px |

### Contents

Title `SITE.name`, `sr-only` description "Site navigation", then four links:
Docs, Get started, API, MCP (MCP has a `TerminalSquare` icon).

### States

| State | Requirement |
|---|---|
| Closed | not rendered in the accessibility tree |
| Open | focus trapped (Radix), Escape closes, backdrop closes |
| After navigating | closes (`useEffect` on `pathname`) — behaviour preserved |
| Rotating to ≥ 768px while open | remains closable via backdrop/Escape (known minor caveat, not a trap) |

### Required invariants

- `aria-label="Open navigation menu"` on the trigger.
- `sr-only` `SheetDescription` present (Radix requires a description).
- No link may be reachable only by hover or gesture.
- Width must never exceed `85vw`.

### Verification

`interact.mjs` → `probe-hamburger-drawer-box` width in 272–288 at 375px;
`shoot.mjs` → no horizontal overflow introduced.

---

## `MobileNav` — docs drawer (`mobile-nav.tsx`)

### Layout

| Property | Measured | Target |
|---|---|---|
| Width at 375px | content width | 320px (`w-80`, capped `90vw`) |
| Trigger | 343 × 32 ("Browse documentation") | ≥ 44px tall |
| Scroller | client 756 / scroll 826 | unchanged (works) |
| Link rows | 36px | ≥ 44px |
| Visible below | `lg` (1024px) | unchanged |

### Required invariants

- `aria-label`/text "Browse documentation" preserved.
- The scroller pattern (`min-h-0 flex-1 overflow-y-auto`) unchanged — it is
  measured working and is the reason 17 links are reachable.
- `sr-only` description "Pages and version switcher" preserved.

### Verification

`interact.mjs` → `probe-docs-drawer-links` (17), `probe-docs-drawer-scroll`;
geometry → width ≈ 320 at 375px.

---

## `DocSearchDialog` (`doc-search-dialog.tsx`)

### Layout — the critical specification

| Property | Measured (375×812) | Target |
|---|---|---|
| Dialog height | 962px | ≤ 812px |
| Dialog top | −75px | ≥ 0 |
| Input top | **−74.5px** | **≥ 0 and visible** |
| Result list height | 912px | ≤ 400px, scrolls |
| List `max-height` | `none` | `400px` (and dialog capped by `dvh`) |
| Trigger | 38 × 32 | ≥ 44px hit area |

### States

| State | Requirement |
|---|---|
| Closed | not in the tree |
| Open, empty query | dialog fits viewport; input visible and focused; no results message visible |
| Open, with results | list scrolls inside the dialog; results readable |
| Open, no matches | "no results" state visible within the viewport |
| Selecting a result | navigates, closes |
| Escape / backdrop | closes (Radix) |

### Required invariants

- Radix focus trap and auto-focus **preserved** — but auto-focus must land on a
  *visible* input, which is the point.
- `cmdk` filtering and result rendering unchanged.
- Keyboard shortcut (⌘K / Ctrl+K) unchanged.
- Accessible title/description preserved.

### The failure to prevent

A dialog taller than the viewport that Radix centres: `top = (viewportHeight −
dialogHeight) / 2`, negative, putting the input off-screen. Two independent
containment layers must prevent this — one cap on the list and one on the dialog
itself.

### Verification

`interact.mjs` at 320/375/430/768/1024: `input.top ≥ 0`, `dialog.height ≤
viewportHeight`. Before/after screenshots required.

---

## `DocCopyButton` (`doc-copy-button.tsx`)

| Property | Measured | Target |
|---|---|---|
| Inline control | 28 × 28 | ≥ 44 × 44 (`size-11`) |
| More-options control | 35 × 32 | ≥ 44px |
| Menu items | 165 × 32 | ≥ 44px rows |
| Menu position | `left: 0`, width 175 | inside viewport |

**Invariants:** the four actions and their order (Copy as markdown, Copy page URL,
View raw markdown, Download .md); `aria-label="Copy code block"` /
`"More copy options"`; clipboard behaviour.

---

## `DocsSidebar` (`docs-sidebar.tsx`)

| Property | Measured | Target |
|---|---|---|
| Link rows | 240 × 36 | ≥ 44px |
| `aria-current` | correct (`active ? "page" : undefined`) | **unchanged — this is the reference implementation** |
| Visibility | `hidden lg:block` + mobile variant | unchanged |
| Section grouping | unchanged | unchanged |

---

## `VersionSwitcher` (`version-switcher.tsx`)

| Property | Measured | Target |
|---|---|---|
| Trigger | 232 × 38 | ≥ 44px hit area |
| Menu | 264 × 136 at `left: 70` | width 256 (`w-64`) once compilation is restored |
| Menu items | 28px | ≥ 44px |
| Icon size | `size-3.5` undstyled | 14px once restored |

**Invariants:** version list and ordering; routing on select; `aria-label`
"Documentation version: …"; menu stays inside the viewport at 375px.

---

## `SiteFooter` (`site-footer.tsx`)

| Property | Measured | Target |
|---|---|---|
| Link height | 16px | ≥ 44px row |
| Link set | lauren-di, Terms, Privacy, Info, Contact, Docs, MCP, Source | unchanged |
| Landmark | `<footer>` | unchanged |

**Invariants:** every link keeps its destination; ordering unchanged; the
`lauren-di` brand row unchanged.

---

## `SiteHeader` nav — active state (cross-cutting)

| Property | Requirement |
|---|---|
| Active detection | derived from `usePathname()`, same predicate as today's styling |
| Attribute | `aria-current="page"` on exactly the active link, `undefined` on others |
| Visual cue | non-colour (border or weight), in addition to colour |
| No new state | must not introduce a second source of truth for the route |

---

## `globals.css`

| Addition | Specification |
|---|---|
| `@source` | `@source "../../components/site";` — relative to `src/app/` |
| Auto detection | **kept** (do not use `source(none)`) |
| Reduced motion | one `@media (prefers-reduced-motion: reduce)` rule; drop transform, keep opacity |
| Existing rules | `overflow-x: clip`, inline-code wrapping, `.markdown-code` rules — all unchanged |

---

## Behaviour matrix: before → after

| Component | Property | Before | After |
|---|---|---|---|
| Button | icon hit area | 36 × 36 | ≥ 44 × 44 |
| Button | text hit area | 32/36/40 | ≥ 44 (touch) |
| SiteHeader | height | 36px | 56px |
| SiteHeader | control gap | 8px | ≥ 12px |
| SiteHeader | active state | colour only, no AT signal | `aria-current` + non-colour cue |
| Primary drawer | width @375 | 136.16px | 288px |
| Primary drawer | link height | 24px | ≥ 44px |
| Docs drawer | width @375 | content | 320px |
| Docs drawer | trigger height | 32px | ≥ 44px |
| Search | dialog height @812 | 962px | ≤ 812px |
| Search | input top | −74.5px | ≥ 0 |
| Search | list max-height | none | 400px + `dvh` cap |
| Copy button | inline control | 28 × 28 | ≥ 44 × 44 |
| Sidebar | link height | 36px | ≥ 44px |
| Version menu | item height | 28px | ≥ 44px |
| Footer | link row | 16px | ≥ 44px |
| Globals | reduced motion | ignored | honoured |
| Globals | source scanning | gitignore-limited | explicit `@source` + tracking |
