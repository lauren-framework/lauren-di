<!-- mf:status=DONE -->
# Component inventory

Every component class that affects responsive behaviour, with its per-viewport
behaviour as measured. Components are grouped by the layer they live in.

## 1. Primitives — `src/components/ui/` (13 files)

These are shadcn/ui components on Radix and they are **tracked** (they are
under `website/src/components/ui/`, which no ignore pattern matches), so their
utilities *are* compiled.

| Component | Variants / sizes | Measured size | Responsive notes |
|---|---|---|---|
| `Button` | 6 variants × 4 sizes | `sm` 32px, `default` 36px, `lg` 40px, `icon` 36px | all four sizes < 44px; `className` passthrough is the only escape hatch |
| `Card` | — | fluid | none |
| `Dialog` | Radix | centred, `max-w-[calc(100%-2rem)]` | containment depends on children (see §4) |
| `Sheet` | Radix dialog, 4 sides | full height | width comes from the caller |
| `Command` | `cmdk` | fluid | list height set by caller |
| `DropdownMenu` | Radix | item height 32px | below 44px |
| `ScrollArea` | Radix | fluid | used by both drawers |
| `Input` | — | `h-9` = 36px, font 16px | 16px font prevents iOS zoom — correct |
| `Textarea` | — | 64px at `/contact` | 16px font |
| `Label` | — | inline | none |
| `Badge` | 4 variants | auto | version pill, hidden below `sm` |
| `Toast` / `Toaster` | Radix | — | fixed position |

Note on `Button`: because it uses `cva` with a `size` prop, the class order in
`cn()` decides what a caller can override. Measured with the project's own
`tailwind-merge`:

```
twMerge('size-9', 'h-11 w-11')  ->  'size-9 h-11 w-11'    // size-9 NOT removed
twMerge('size-9', 'size-11')    ->  'size-11'             // replaced correctly
twMerge('h-8 px-3', 'min-h-11 py-2') -> 'h-8 px-3 min-h-11 py-2'
```

So `size="icon"` cannot be enlarged with `h-11 w-11` — both `size-9` and
`h-11`/`w-11` survive and the winner becomes a stylesheet-order accident. It
*must* be overridden with `className="size-11"`, which `tailwind-merge` collapses
correctly. This matters for the touch-target fix: the safe call-site form is
`className="size-11"` for icon buttons and `className="min-h-11"` for text
buttons (where height, not the `size-*` shorthand, is the constraint).

## 2. Layout shell — `src/components/site/` (14 files, **all untracked — see defect**)

This is the directory the `site/` gitignore pattern swallows. Their utilities
are the ones missing from the stylesheet.

| Component | Role | Declared responsive behaviour | Measured behaviour |
|---|---|---|---|
| `site-header.tsx` | sticky header, all pages | `sticky top-0 z-40`, inner bar `h-14`, `md:flex` nav, `sm:` gaps | bar measures **36px**, not 56px (`.h-14` absent) |
| `mobile-nav.tsx` | two drawers | `md:hidden` trigger; `w-72 max-w-[85vw]` and `w-80 max-w-[90vw]` | drawers measure **136px** (all three width utilities absent) |
| `doc-search-dialog.tsx` | ⌘K search overlay | `CommandList` `max-h-[400px]` | list height **912px**, `maxHeight: none` |
| `theme-toggle.tsx` | light/dark | `size="icon"` | 36 × 36 |
| `docs-sidebar.tsx` | docs tree | `hidden lg:block` + mobile variant | links 240 × 36 |
| `version-switcher.tsx` | docs version menu | dropdown | 232 × 38 trigger, 28px items |
| `version-badge.tsx` | version pill | `hidden sm:inline-flex` | correct |
| `doc-toc.tsx` | in-page TOC | `hidden xl:block` | not rendered below `xl` |
| `doc-copy-button.tsx` | copy page/code | dropdown | 28 × 28 (code), 108–232 × 32 |
| `doc-pager.tsx` | prev/next | `sm:flex-row` | stacks correctly |
| `site-footer.tsx` | footer | grid | link rows **16px** high |
| `contact-form.tsx` | the form | stacked | 16px inputs, submit 36px |
| `mcp-playground.tsx` | MCP demo | `md:` two-column | JSON scrolls in its box, no page widening |
| `legal-page.tsx` | legal shell | `md:` prose | fine |

## 3. Hooks — `src/hooks/`

| Hook | Behaviour | Used? |
|---|---|---|
| `use-mobile.ts` → `useIsMobile()` | `matchMedia('(max-width: 767px)')`, returns `boolean` | **No importers.** Dead code, and it trips `react-hooks/set-state-in-effect` |
| `use-toast.ts` | toast state | used by contact form |

Because `useIsMobile` is unused, **all responsive branching is CSS-only**. Any
proposal that introduces JavaScript viewport detection would be a regression in
approach as well as a hydration risk.

## 4. Per-viewport behaviour of the components that change

### `SiteHeader`

| Viewport | Rendered shape | Measured |
|---|---|---|
| 320×568 | hamburger + logo + search + theme | bar 36px, hamburger 36×36, search 38×32 |
| 375×812 | same | bar 36px |
| 430×932 | same | bar 36px |
| 768×1024 | hamburger hidden, horizontal nav appears | bar 36px |
| 1024×768 | + version badge visible (`sm:`) | bar 36px |
| 1280×800 | unchanged | bar 36px |
| 1440×900 | unchanged | bar 36px |
| 1920×1080 | unchanged, inner bar capped at `max-w-7xl` (1280px) | bar 36px |

The header **never reaches its declared 56px at any viewport**, on any route,
because `.h-14` is not in the stylesheet at all. This is uniform, not
viewport-specific, which is why it is a P0.

### `MobileNav` primary drawer

| Viewport | Declared width | Measured | Links |
|---|---|---|---|
| 320×568 | `min(288, 85vw=272)` = 272px | 136px | 24px high |
| 375×812 | `min(288, 318.75)` = 288px | **136.16px** | 103 × 24 |
| 430×932 | 288px | 136px | 24px |
| ≥768 | not rendered (`md:hidden`) | — | — |

Both `w-72` and `max-w-[85vw]` are absent from the CSS, so the drawer takes its
width from content.

### `MobileDocsNav` drawer

| Viewport | Declared | Measured |
|---|---|---|
| 320–1023 | `min(320, 90vw)` | content width |
| 375×812 | 320px | scroller 756 client / 826 scroll — the 17 nav links overflow and scroll |
| ≥1024 | not rendered (`lg:hidden`) | — |

### `DocSearchDialog`

| Viewport | Declared | Measured (empty state) | Measured (with query) |
|---|---|---|---|
| 320×568 | list ≤ 400px | grows past viewport | usable |
| 375×812 | list ≤ 400px | dialog `top -75, bottom 887, h 962`, input `top -74` | `top 45, bottom 767`, 11 results |
| 430×932 | ≤ 400px | exceeds 932 too | usable |
| ≥768 | ≤ 400px | exceeds and is clipped oddly | usable |

`max-h-[400px]` is absent, so `cmdk`'s list expands to content height.

## 5. Components that behave correctly and must not be disturbed

| Component | Why it is already right |
|---|---|
| `components/markdown.tsx` | block code scrolls in its own box; inline code wraps (`overflow-wrap: anywhere`); tables wrap |
| `mcp-playground.tsx` | long JSON stays inside its scroll container at every width |
| `doc-pager.tsx` | stacks below `sm`, two-column above |
| `doc-toc.tsx` | refuses to render below `xl` rather than cramping |
| `Input` / `Textarea` | 16px font prevents iOS focus zoom |
| `version-badge.tsx` | correctly hidden at the smallest widths |

## 6. Component-level conclusion

The defect is **not spread across the component set**. It is concentrated in
exactly the four `src/components/site/` files whose layout classes are
viewport-defining (`site-header`, `mobile-nav`, `doc-search-dialog`, plus
`doc-copy-button`'s `size-8`). Everything else either lives in tracked
directories (so compiles) or uses utilities that also appear elsewhere (so
compile anyway). That concentration is what makes the fix tractable: restore
the compiler's view of one directory, and the declared design returns.
