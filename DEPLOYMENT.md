# Deploying the lauren-di website

This file tells a person **or another agent** how to build, check, deploy and maintain the
documentation website in `website/`. Everything here was written for this repository's layout;
commands marked *(untested)* have not been run against a live account.

```
docs/            the markdown (single source of truth for the latest version)
docs/_nav.json   the sidebar: sections, order and which directories each section contains
website/         the Next.js site (versioned docs, copy as markdown, MCP, contact form, legal pages)
netlify.toml     Netlify config (full server) — the intended production target
wrangler.jsonc   Cloudflare Workers config (static export)
deploy/wasmer/   Wasmer Edge config (static export)
```

**Production target:** Netlify at **https://lauren-di.lauren-py.dev**. That address is
`siteUrl` in `website/src/site.config.ts`; it drives every canonical URL, Open Graph URL,
`sitemap.xml` and `robots.txt`. The mkdocs reference site remains at
`lauren-framework.github.io/lauren-di` and is deployed by `.github/workflows/docs.yml`; this site is
its replacement-in-progress for versioned docs, raw markdown and MCP. Change both places before
pointing a different domain at it.

### Docs pages may live in subdirectories

A page's slug is its path under `docs/` without `.md`, so `docs/guides/scopes.md` is
`/docs/<version>/guides/scopes` and `/api/docs/<version>/guides/scopes.md`. There is no second,
flattened copy. Two route files exist per surface only because Next cannot express "one or more
segments" in one static segment (`[slug]` + `[...slug]`, for pages and for `/api/docs`); both
delegate to the same implementation.

In `docs/_nav.json`, a section lists its pages with `docs`, or claims a whole subdirectory with
`include: ["guides"]` — the files there are the list, so adding a page cannot leave the sidebar
stale. Pages in neither are collected under **More** rather than becoming unreachable. The
repository's `CHANGELOG.md` is served as the `changelog` page from the repository root (see
`REPO_PAGES` in `website/src/lib/docs-server.ts`); never add a second copy under `docs/`.

## 1. Prerequisites

- Node 20+ and [bun](https://bun.sh) (or npm), git.
- Python 3.10+ for `website/scripts/release_docs.py`.
- For the mobile gate: `npx playwright install chromium` (once).
- The CLI of the host you deploy to, **already logged in** (`netlify login`, `wrangler login`,
  `wasmer login`) or its token in the environment for CI. Never commit tokens.

## 2. Before every deploy: run the gates

```bash
cd website
bun install
bun run typecheck
rm -rf repo-docs && mkdir repo-docs && cp -r ../docs/. repo-docs/ && cp ../CHANGELOG.md repo-docs/
bun run build
(cd .next/standalone && PORT=3000 node server.js &)   # leave running
bun run check:mobile http://localhost:3000            # no horizontal overflow on phones; nav reachable; version tag + copy control on every doc page
bun run check:seo http://localhost:3000               # OG/Twitter tags, canonical, footer links, contact form, 404 noindex
python3 <skill>/scripts/validate_website.py ..        # static rules of the standard
```

All must pass. Do not weaken a gate to get green. `check:seo` prints **WARN** lines for the
placeholder logo and unreviewed legal pages: fix them before a public launch (sections 6 and 7).

## 3. Environment variables

All are optional; set them in the **server environment of the host**, never in a committed file.

| Variable | Secret? | Purpose |
| - | - | - |
| `RESEND_API_KEY`, `CONTACT_TO_EMAIL`, `CONTACT_FROM_EMAIL` | key: yes | Contact form delivery by email through Resend. All three needed. |
| `CONTACT_WEBHOOK_URL` | yes (URL is a credential) | Contact form delivery by JSON POST (Slack, Discord, Zapier, Formspree...). Used when the email trio is not complete. |
| `NEXT_PUBLIC_BASE_PATH` | no | Sub-path for static hosting under `/<repo>` (GitHub Pages project sites). Build-time. |

With neither contact method set, `/contact` shows a `mailto:` fallback instead of silently dropping
messages. Contact email in use: `platform@lauren-py.dev`.

`.env.example` in `website/` lists every variable with an empty value. Static targets (Cloudflare, Wasmer, GitHub Pages) have no server, so the form is replaced
by the `mailto:` link there by design.

Local development: `cp website/.env.example website/.env.local` and fill in what you need.

## 4. Choose a target

| | Netlify | Cloudflare Workers | Wasmer Edge | Docker |
| - | - | - | - | - |
| Serves | full site | static export | static export | full site |
| `/api/mcp`, `/api/docs`, `/api/contact` | yes | no | no | yes |
| Contact form | works if configured | mailto link | mailto link | works if configured |

Use Netlify or Docker when the MCP endpoint or the form must work. `node website/scripts/deploy.mjs
<netlify|cloudflare|wasmer> [--prod] [--dry-run]` wraps the commands below; run it with `--dry-run`
first and read the plan.

### Netlify (live at https://lauren-di.lauren-py.dev)

```bash
netlify login
netlify api listAccountsForUser | grep -E '"slug"|"name"'        # the account SLUG, not the team name
netlify sites:create --name lauren-di-docs --account-slug <slug>   # links this folder
# set variables from your shell, not typed inline:
netlify env:set CONTACT_WEBHOOK_URL "$CONTACT_WEBHOOK_URL"
netlify deploy --build --prod                                     # run from the repository root, ~2 min
```

The production site was created and deployed this way on 2026-12-05:

| | |
|---|---|
| Project | `lauren-di-docs` — https://app.netlify.com/projects/lauren-di-docs |
| Project id | `1e762b5b-5dc8-4c45-b334-48b675a94b22` |
| Site URL | https://lauren-di.lauren-py.dev (`force_ssl` on) |
| Netlify subdomain | https://lauren-di-docs.netlify.app |
| TLS | Let's Encrypt `*.lauren-py.dev`, `ssl: true`, valid 2026-11-05 → 2027-02-03 |

- `sites:create` with the team *name* as `--account-slug` returns `404 Not Found`; use the slug.
- `publish` in `netlify.toml` is `.next`. It is resolved **relative to `base`** (`website`), so
  `.next` resolves to `website/.next` and the Next.js plugin finds it. `website/.next` resolves to
  `website/website/.next` and fails with "publish directory was not found". `netlify build --dry`
  prints the resolved `publish` path — check it after any edit to `[build]`.
- Commit the `.netlify/` line the CLI adds to `.gitignore`.
- **Deploy before attaching the domain.** `netlify api updateSite --data
  '{"site_id":"<id>","custom_domain":"<host>"}'` posts the field one level too deep for this
  endpoint and silently leaves `custom_domain: null`. Until the site has a production deploy there
  is nothing to attach to anyway. Use the raw call instead, which was the one that stuck:

  ```bash
  TOKEN=$(python3 -c "import json;d=json.load(open('$HOME/.config/netlify/config.json'));print(d['users']['<user id>']['auth']['token'])")
  curl -s -X PUT -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
    -d '{"custom_domain":"lauren-di.lauren-py.dev"}' \
    "https://api.netlify.com/api/v1/sites/<site id>"
  ```

  `netlify domains:add` does not exist in CLI 27.20; `netlify api getSite` is the read-back.
- Because `lauren-py.dev` is a Netlify DNS zone on this account, attaching the domain **creates the
  `NETLIFY lauren-di.lauren-py.dev -> lauren-di-docs.netlify.app` record automatically**
  (`netlify api getDnsZone --data '{"zone_id":"69fe178e1f09b116a3a3e580"}'` lists it). The zone's
  existing records are the apex and `www` (→ `lauren-website`) and `ai` (→ `lauren-ai-website`); a
  new subdomain is additive and does not disturb them. No wait for propagation: the record resolved
  on the first `dig`.

### Cloudflare Workers (static export, wrangler)

```bash
wrangler login            # CI: CLOUDFLARE_API_TOKEN + CLOUDFLARE_ACCOUNT_ID
node website/scripts/deploy.mjs cloudflare
```

`wrangler.jsonc` is an assets-only Worker serving `website/out`. `wrangler deploy --dry-run`
accepted it; a live deploy was *(untested)*. Custom domain: add
`"routes": [{ "pattern": "docs.example.com", "custom_domain": true }]` (the zone must be on the same
Cloudflare account).

### Wasmer Edge (static export, wasmer)

```bash
wasmer login              # CI: WASMER_TOKEN
node website/scripts/deploy.mjs wasmer     # builds, stages website/out into deploy/wasmer/public, runs `wasmer deploy`
```

*(untested)* — the layout mirrors Wasmer's official static-website template. The first run is
interactive and writes `deploy/wasmer/app.yaml`; commit it. For CI use
`wasmer deploy --non-interactive --app-name <name> --owner <namespace>`.

### Docker (any host)

```bash
docker build -f website/Dockerfile -t lauren-di-docs .
docker run --rm -p 3000:3000 -e CONTACT_WEBHOOK_URL lauren-di-docs
```

`website/Caddyfile` shows TLS termination in front of it.

## 5. Domain and TLS

Site URL in `website/src/site.config.ts`: `https://lauren-di.lauren-py.dev`. Keep `siteUrl` equal to
the real public origin: it drives canonical URLs, Open Graph URLs, `sitemap.xml` and `robots.txt`.
`check:seo` derives the prefix it should find from the home page's canonical URL, so a wrong
`siteUrl` fails the gate rather than passing quietly.

- **Netlify:** see the section above — the domain is attached, `force_ssl` is on and the
  Let's Encrypt certificate for `*.lauren-py.dev` was issued within a minute of the deploy. If the
  parent zone is on Netlify DNS the record is created for you; otherwise add a CNAME to
  `<site>.netlify.app`. Poll with `curl -sI https://lauren-di.lauren-py.dev`; a certificate error
  (curl exit 60) right after attaching is normal.
- **Cloudflare / Wasmer:** see their sections; verify with `curl`.

## 6. Adding your logo

The scaffolder ships a **placeholder** monogram so the site is never logo-less. To use your own:

This site already ships the project's real logo, so there is nothing to replace unless the mark
changes:

1. `website/public/logo.png` (256×256, the lauren mark) is the header/footer logo, chosen by
   `logo.src` in `website/src/site.config.ts`. A square mark that reads at 32×32, no text.
2. `website/src/app/icon.png` (64×64) is the favicon; add `apple-icon.png` (180×180) beside it for
   iOS if you want one.
3. `logo.isPlaceholder` is already `false`. If the mark changes, regenerate the favicon from the new
   logo and re-run `bun run check:seo`.
4. Optional, for a designed social card: delete the folder `website/src/app/og.png/` and put your
   image at `website/public/og.png` (exactly 1200×630, PNG, under 1 MB). Without it, a card with
   the site name, tagline and the logo is generated at build time and served at `/og.png`.
5. Rebuild and run `bun run check:seo`: it must print no placeholder-logo warning, and it fetches
   `/logo.png`, the favicon and the OG image to prove they resolve.

The header and footer read `SITE.logo.src`; do not hard-code the path anywhere else.

## 7. Legal pages and contact details

`/terms-of-service`, `/privacy-policy`, `/info` and `/contact` are linked from the footer on every
page. The legal text in `website/src/lib/legal.ts` is a **draft** that describes what this site does
(contact form, hosting logs, theme preference). Before launch: edit it to match your real
practices, have a qualified person review it, set `legalReviewed: true` and update `effectiveDate` in
`site.config.ts`. Contact email in use: `platform@lauren-py.dev`.

## 8. Verify the live site

```bash
SITE=https://lauren-di.lauren-py.dev
for p in / /info /terms-of-service /privacy-policy /contact /robots.txt /sitemap.xml /logo.png \
         /docs/latest/getting-started /docs/latest/guides/scopes /api/docs/0.1.0/guides/scopes.md; do
  printf '%s %s\n' "$(curl -sL -o /dev/null -w '%{http_code}' $SITE$p)" "$p"
done
curl -s $SITE/ | grep -o '<meta property="og:[a-z:]*" content="[^"]*"' | head      # Open Graph tags
curl -s -o /dev/null -w '%{http_code} %{content_type}\n' $SITE/og.png    # 200 image/png
curl -s $SITE/api/docs | head -c 200                                              # full-server targets only
curl -s -X POST $SITE/api/contact -H 'content-type: application/json' -d '{}' -w ' %{http_code}\n'   # 400 = validation works
bun run check:seo $SITE        # (from website/) the same checks, automated
bun run check:mobile $SITE     # full-server targets
```

Every line should be `200` (or `400` for the empty contact post). Preview a link card with the
platform's debugger (Facebook Sharing Debugger, LinkedIn Post Inspector, X card preview) after the
first deploy; they cache aggressively.

## 9. Releasing a new version

```bash
git tag v<old-version>                                  # tag the release you are freezing, BEFORE docs move on
# edit docs/ for the new version, update CHANGELOG.md
python3 website/scripts/release_docs.py <new-version> --title "What changed"
```

This freezes the old docs from their tag into `website/content/docs/<old>/`, marks it archived and
promotes the new version in `website/versions.json`. Re-run the gates, add a `CHANGELOG.md` entry, and
redeploy.

## 10. Rollback

- **Netlify:** Deploys tab → pick a previous deploy → *Publish deploy* (or `netlify api restoreSiteDeploy`).
- **Cloudflare:** `wrangler rollback`.
- **Wasmer:** `wasmer app version` lists versions *(untested)*.
- **Docker:** run the previous image tag.
- Always: `git revert` the change and redeploy so the repository matches production.

## 11. Troubleshooting

| Symptom | Cause / fix |
| - | - |
| `sites:create` → `404 Not Found` | Used the team name as `--account-slug`; use the slug from `listAccountsForUser` |
| Netlify: "publish directory was not found" | `publish` must be `.next` in the root `netlify.toml`: it is resolved relative to `base = "website"`, so `website/.next` becomes `website/website/.next` |
| `check:mobile` / `check:seo` crash on "undefined" or find no pages | The server cannot see the docs: copy `docs/` (and `CHANGELOG.md`) to `website/repo-docs/` before `bun run build` |
| `/docs/<version>/guides/...` is 404 | The page is not in `docs/` at that path, or a frozen snapshot predates it. Archived versions only have the pages that release shipped |
| The changelog page is 404 | `CHANGELOG.md` is not beside the served docs: `cp ../CHANGELOG.md repo-docs/` (the deploy configs already do this) |
| Link previews show no image | `siteUrl` empty or wrong; OG URLs must be absolute and public. Fix `site.config.ts`, redeploy, re-scrape |
| Contact form says "not configured" | Neither delivery method is set in the host's environment (section 3) |
| Page scrolls sideways on a phone | A grid/flex child lacks `min-w-0`; see the skill's `references/mobile.md`; `check:mobile` names the element |
| Styling fix not visible in `bun run dev` | The dev server can serve stale CSS; verify on a production build |
| `/api/*` is 404 on Cloudflare/Wasmer | Expected: static export. Use Netlify or Docker for MCP, `/api/docs` and the contact API |
