<!-- mf:status=DONE -->
# Application overview

The `website/` application is the marketing and documentation front end for
the `lauren-di` Python package. It is a single Next.js 16 App Router project
that serves four distinct kinds of surface, and each one has a different
relationship to mobile.

## What the application is for

1. **Explain the package** — a home page that states what `lauren-di` is and
   routes a visitor to install instructions, the docs, or the repository.
2. **Serve the documentation** — a versioned markdown reader over the
   repository's own `docs/` tree, plus the `CHANGELOG.md`.
3. **Let a visitor evaluate or contact** — a contact form with server-side
   validation, and an interactive MCP playground that lets a visitor try the
   published MCP endpoint from the browser.
4. **Answer machines** — `llms.txt`, the JSON `/api/docs` family, and the
   `/api/mcp` endpoint. These are not human surfaces but they share the
   deployment.

## Surfaces and their routes

| Surface | Route(s) | Rendering | Human-facing |
|---|---|---|---|
| Home | `/` | static | yes |
| Docs index | `/docs` | static | yes |
| Version index | `/docs/[version]` | static per version | yes |
| Doc page (one level) | `/docs/[version]/[slug]` | static per page | yes |
| Doc page (nested) | `/docs/[version]/[...slug]` | static per page | yes |
| Info/legal hub | `/info` | static | yes |
| Contact | `/contact` | static shell + server action route | yes |
| Privacy policy | `/privacy-policy` | static, draft content | yes |
| Terms of service | `/terms-of-service` | static, draft content | yes |
| Docs API | `/api/docs`, `/api/docs/[version]/[slug]`, `/api/docs/[version]/[...slug]` | route handler | no |
| MCP endpoint | `/api/mcp` | route handler | no (driven by the playground) |
| LLM index | `/llms.txt` | route handler | no |

## The three navigation levels

The header is the only persistent control, and it changes shape three times
across the viewport range. This is the axis the mobile work turns on:

1. **Desktop (≥768px):** a horizontal bar — wordmark, primary nav links, a
   search trigger, a documentation version switcher, and a theme toggle.
2. **Mobile (<768px):** the same bar, but the primary links collapse into a
   hamburger that opens a `Sheet` drawer, and a second, separate drawer
   handles the documentation tree when the visitor is inside `/docs`.
3. **Inside the docs reader (all widths):** a two-column layout — a
   `docs-sidebar` tree on the left at `lg` and above, and an in-page table of
   contents on the right; both collapse on narrow screens.

## State that the layout depends on

| State | Owner | Effect on layout |
|---|---|---|
| `useIsMobile()` — `matchMedia('(max-width: 767px)')` | `src/hooks/use-mobile.ts` | selects mobile vs desktop navigation branch |
| Sheet open/closed | `src/components/ui/sheet.tsx` (Radix Dialog) | hamburger drawer and docs drawer |
| `usePathname()` | `next/navigation` | closes the drawer on navigation |
| Theme (`light`/`dark`/`system`) | `next-themes` | dark custom-property block |
| Search dialog open | `cmdk` `CommandDialog` | overlay search |
| `?version=` / route segment | route params | which docs tree is shown |

## Content pipeline

Markdown is not authored in the app. `docs/` at the repository root is the
source of truth, copied into `website/repo-docs/` at build time by nox, by
Netlify, and by the Dockerfile. `CHANGELOG.md` is copied alongside and served
as the `changelog` slug. The docs reader parses front matter, renders through
`react-markdown` with `remark-gfm` and `rehype-highlight`, and builds a table
of contents from the heading tree.

Because the content arrives as build-time files, the docs reader has one
structural property that matters for responsive work: **page length is
unbounded and unknown at build time**, so any sticky, scroll-spy or drawer
behaviour has to cope with documents far taller than the viewport.

## Where mobile risk concentrates

Reading the component set before measuring anything, five places are
structurally at risk, and the baseline confirms all five:

1. **The header** — its height, its sticky offset, and its internal control
   sizes are what every other sticky element is positioned against.
2. **The two drawers** — `mobile-nav.tsx` owns both the primary drawer and the
   docs drawer, and their widths are declared as `w-72 max-w-[85vw]`.
3. **The search dialog** — `doc-search-dialog.tsx` sets
   `max-h-[400px]` on the result list and relies on the dialog primitive for
   viewport containment.
4. **The docs reader** — sidebar plus TOC plus a long article, all of which
   have to reflow without horizontal scrolling.
5. **The contact form and MCP playground** — the only two places with real
   text inputs and a submit control, and therefore the only places where the
   virtual keyboard changes the layout.

## Boundaries that must not move

Any change proposed later in this run has to preserve:

- The URL scheme, including nested doc slugs such as
  `/docs/0.1.0/guides/scopes` and the `changelog` and `reference` slugs.
- The machine surfaces (`/llms.txt`, `/api/docs*`, `/api/mcp`) byte-for-byte
  in contract.
- The light/dark OKLCH token set and the shadcn "new-york" identity.
- Static export compatibility (`PAGES_EXPORT=1`), because the Pages build
  shares the same components.
- That every feature remains reachable without hover and without a gesture.
