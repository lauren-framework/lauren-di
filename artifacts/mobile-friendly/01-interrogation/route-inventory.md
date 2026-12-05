<!-- mf:status=DONE -->
# Route inventory

Every route reachable in the application, its rendering mode, and whether it is
a human-facing surface. Verified against `website/src/app/` and by requesting
each URL against the standalone server on `:3320`.

## Human-facing pages

| Route | Source | Rendering | Viewports tested | Notes |
|---|---|---|---|---|
| `/` | `app/page.tsx` | static | all 8 | hero, three CTAs, feature grid |
| `/docs` | `app/docs/page.tsx` | static | all 8 | docs landing, version chooser |
| `/docs/[version]` | `app/docs/[version]/page.tsx` | static per version | all 8 | version index (`/docs/0.1.0`) |
| `/docs/[version]/[slug]` | `app/docs/[version]/[slug]/page.tsx` | static per page | all 8 | e.g. `/docs/0.1.0/getting-started`, `/docs/0.1.0/reference`, `/docs/0.1.0/changelog` |
| `/docs/[version]/[...slug]` | `app/docs/[version]/[...slug]/page.tsx` | static per page | all 8 | nested, e.g. `/docs/0.1.0/guides/scopes` |
| `/info` | `app/info/page.tsx` | static | all 8 | legal/links hub |
| `/contact` | `app/contact/page.tsx` | static shell, `ContactForm` client island | all 8 | the only real form |
| `/privacy-policy` | `app/privacy-policy/page.tsx` | static, draft content | all 8 | `legalReviewed: false` |
| `/terms-of-service` | `app/terms-of-service/page.tsx` | static, draft content | all 8 | `legalReviewed: false` |
| (not found) | `app/not-found.tsx` | static | 8 | probed as a real surface |

Doc routes are generated from `website/repo-docs/`, which nox/Netlify/the
Dockerfile copy from `../docs` plus `../CHANGELOG.md`. The slug set is therefore
content-driven and grows with the repository's documentation.

## Machine surfaces (not human-facing, in scope only for regression)

| Route | Source | Purpose |
|---|---|---|
| `/llms.txt` | `app/llms.txt/route.ts` | LLM index |
| `/api/docs` | `app/api/docs/route.ts` | docs index as JSON |
| `/api/docs/[version]/[slug]` | `app/api/docs/[version]/[slug]/route.ts` | one doc as JSON |
| `/api/docs/[version]/[...slug]` | `app/api/docs/[version]/[...slug]/route.ts` | nested doc as JSON |
| `/api/mcp` | `app/api/mcp/route.ts` | MCP endpoint |
| `/api/contact` | `app/api/contact/route.ts` | contact form handler |

These are excluded from responsive judgement (they render no layout) but are
included in the regression contract: nothing this run changes may alter their
response shape, and the *rendering* of `/api/mcp` output inside the MCP
playground is in scope.

## Route count

- 10 human-facing surfaces (9 routes + not-found).
- 6 machine surfaces.
- Docs routes are parameterised over version × slug, so the human route count
  in production is `9 + (number of doc pages)`.

## Navigation entry points, per surface

| Surface | Reached from | Reaches |
|---|---|---|
| `/` | header wordmark, footer, external links | all of the below |
| `/docs` | header "Docs", home CTA, footer | every doc page |
| doc page | `/docs`, sidebar, TOC, prev/next pager, search | sibling docs, anchors |
| `/contact` | header (mobile drawer), footer, `/info` | `/api/contact` |
| `/info` | footer | legal pages, contact, repo |
| legal pages | `/info`, footer | `/info` |
| search overlay | header trigger on every page | any doc page |

## Observations that constrain later phases

1. **The header is the only navigation element present on all 10 surfaces.** A
   defect in it is a defect everywhere — which is exactly what the baseline
   found (`h-14` missing → 36 px bar).
2. **The docs reader has four independent navigation affordances** (sidebar,
   TOC, pager, search). It is the surface most resilient to a single
   navigation failure, and also the one where an overlay mistake costs most
   reading area.
3. **`/contact` is the only surface with text inputs**, so it is the only place
   the virtual keyboard matters. `/api/mcp` output is rendered in the
   playground on `/` (and `/info`), which is the only place a long, unwrapped
   payload could widen the page — and it does not.
4. **Legal pages are drafts** (`legalReviewed: false`,
   `effectiveDate: "2026-12-05"` in `website/src/site.config.ts`). They must
   keep that marker; this run does not touch their content status.
