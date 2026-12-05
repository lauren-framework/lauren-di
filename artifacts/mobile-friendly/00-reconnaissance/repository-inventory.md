<!-- mf:status=DONE -->
# Repository inventory

Baseline captured 2025-12-05 against commit `08bcabe` on branch
`chore/production-hardening`, working tree clean apart from the run's own
`artifacts/` directory.

## Framework and runtime

| Item | Value | Source |
|---|---|---|
| App framework | Next.js `^16.1.1`, App Router | `website/package.json` |
| React | `^19.0.0` (`react-dom` `^19.0.0`) | `website/package.json` |
| Language | TypeScript `^5`, strict | `website/tsconfig.json` |
| Package manager | `bun` in the Netlify build; `npx`/`npm` locally | `netlify.toml` `command = "bun install && ..."` |
| Node | 22 (`NODE_VERSION = "22"`) | `netlify.toml` |
| Rendering | SSR by default; static export when `PAGES_EXPORT=1` | `website/next.config.ts` |
| Output | `output: "standalone"` unless exporting | `website/next.config.ts` |
| Images | `images.unoptimized: true` | `website/next.config.ts` |

## CSS and styling stack

| Item | Value | Source |
|---|---|---|
| CSS engine | Tailwind CSS `^4` via `@tailwindcss/postcss` | `website/package.json`, `website/postcss.config.mjs` |
| Entry stylesheet | `src/app/globals.css` | — |
| Tailwind import style | `@import "tailwindcss"` — **no `tailwind.config.js`, no explicit `@source` list** | `src/app/globals.css:1` |
| Animation utilities | `tw-animate-css` `^1.3.5` | `src/app/globals.css:2` |
| Component convention | shadcn/ui "new-york", RSC, TSX | `website/components.json` |
| Class merge helper | `clsx` + `tailwind-merge` (`cn()`) | `website/package.json` |
| Dark mode | `@custom-variant dark (&:is(.dark *))`, driven by `next-themes` | `src/app/globals.css:4` |

## Design tokens

Tokens are declared twice: `@theme inline` maps Tailwind names onto CSS
custom properties, and `:root` / `.dark` blocks hold the OKLCH values.

| Group | Count | Examples |
|---|---|---|
| Colour roles | 33 | `--color-background`, `--color-primary`, `--color-sidebar-*`, `--color-chart-1..5` |
| Radii | 4 | `--radius-sm/md/lg/xl`, all derived from `--radius: 0.625rem` |
| Fonts | 2 | `--font-geist-sans`, `--font-geist-mono` (via `next/font`) |
| Light/dark schemes | 2 | `:root` (OKLCH) and `.dark` (OKLCH) |

Source: `src/app/globals.css:1-120`.

## Routing

App Router files under `src/app/`, 15 route entry points:

- Pages: `/` (`page.tsx`), `/docs`, `/docs/[version]`,
  `/docs/[version]/[slug]`, `/docs/[version]/[...slug]`, `/info`,
  `/contact`, `/privacy-policy`, `/terms-of-service`.
- Route handlers: `/api/contact`, `/api/docs`, `/api/docs/[version]/[slug]`,
  `/api/docs/[version]/[...slug]`, `/api/mcp`, `/llms.txt`.

## UI library inventory

- Primitives: 13 components in `src/components/ui/` (`button`, `card`,
  `dialog`, `sheet`, `command`, `dropdown-menu`, `scroll-area`, `input`,
  `textarea`, `label`, `badge`, `toast`, `toaster`), all shadcn/ui on Radix.
- Radix packages: `react-dialog`, `react-dropdown-menu`, `react-label`,
  `react-scroll-area`, `react-slot`, `react-toast`.
- Icons: `lucide-react` `^0.525.0`.
- Search: `cmdk` `^1.1.1`.
- Markdown: `react-markdown` `^10.1.0` + `remark-gfm` + `rehype-highlight`
  (highlight.js `^11.11.1`).
- Data: `@tanstack/react-query` `^5.82.0`, `zod` `^4.0.2`.
- Theming: `next-themes` `^0.4.6`.
- Dev/browser tooling: `playwright` `^1.50.0` (dev-only).

## Application components (the ones that shape layout)

`src/components/site/` holds the shell and the responsive-critical pieces:
`site-header`, `mobile-nav`, `doc-search-dialog`, `theme-toggle`,
`docs-sidebar`, `version-switcher`, `version-badge`, `doc-toc`,
`doc-copy-button`, `doc-pager`, `site-footer`, `contact-form`,
`mcp-playground`, `legal-page`.

Hooks: `src/hooks/use-mobile.ts` (single `matchMedia` hook,
`MOBILE_BREAKPOINT = 768`).

## Tests and checks

| Check | Command | Where |
|---|---|---|
| Typecheck | `npm run typecheck` → `tsc --noEmit` | `website/package.json` |
| Lint | `npm run lint` → `eslint .` | `website/package.json` |
| Mobile gate | `npm run check:mobile` → `scripts/check-mobile.mjs` | Playwright |
| SEO gate | `npm run check:seo` → `scripts/check-seo.mjs` | — |
| Aggregate | `uv run nox -s website` | `noxfile.py` |
| Static Pages build | `npm run build:pages` → `scripts/build-pages.mjs` | — |

There is no unit-test runner and no component-level test suite; verification
is typecheck, lint, and the two Playwright script gates.

## Build and deploy

- Local: `npm run build` → `next build`, then static assets are copied into
  `.next/standalone/`.
- Netlify: root `netlify.toml`, `base = "website"`,
  `publish = "website/.next"`, plugin `@netlify/plugin-nextjs`.
- Docs content is staged into `website/repo-docs/` from `../docs` plus
  `../CHANGELOG.md` by nox, by Netlify, and by the Dockerfile. `repo-docs/` is
  gitignored and is not source.
- Production URL: `https://lauren-di.lauren-py.dev`.

## Repository plumbing that affects this app

The repository root `.gitignore` line 37 contains the pattern `site/`, added
so `nox -s docs` output (mkdocs `site/`) stays untracked. Because the pattern
is unanchored and matches at any depth, it also matches
`website/src/components/site/`.

Two consequences, both established by direct measurement in
`baseline-test-results.md`:

1. **Version control:** none of the 14 files in
   `website/src/components/site/` are in `HEAD`
   (`git ls-tree -r HEAD | grep -c components/site/` → `0`), while the other
   50 files under `website/src/` are tracked. A clean clone does not contain
   the site shell at all.
2. **CSS generation:** Tailwind 4's automatic source detection honours
   `.gitignore`, so every utility class that appears *only* in that directory
   is never emitted into the compiled stylesheet.

## Consolidated build/render stack summary

Next.js 16 App Router + React 19 + TypeScript, styled with Tailwind 4
(PostCSS, import-only configuration, no config file, no `@source` list) on a
shadcn/ui Radix component base, themed with OKLCH custom properties through
`next-themes`, rendered server-first with a small client island set
(`site-header`, `mobile-nav`, `doc-search-dialog`, `theme-toggle`,
`doc-copy-button`, `contact-form`, `mcp-playground`).
