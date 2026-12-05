/**
 * Single place that describes the project this website documents.
 *
 * `scripts/scaffold_website.py` resolves the `{{...}}` tokens once; after that
 * this file is edited by hand. Everything user-visible that names the project
 * (header, footer, metadata, MCP server info, llms.txt) reads from here, so
 * re-branding the site never means grepping the components.
 *
 * Client-safe: no node imports.
 */
export const SITE = {
  /** Project name as users know it (package / crate / module / binary name). */
  name: "lauren-di",
  /** One line under the hero heading and in <title>. */
  tagline: "Dependency injection you can read in one sitting",
  /** Longer description for metadata and llms.txt. */
  description: "A standalone dependency-injection container: explicit registration, typed scopes, lifecycle hooks, module visibility. Standard library only.",
  /** GitHub repository URL, no trailing slash. */
  repoUrl: "https://github.com/lauren-framework/lauren-di",
  /** Who operates the site; named in the terms and privacy policy. */
  operator: "the lauren-di maintainers",
  /**
   * Where people reach a human. Shown on /contact and in the legal pages; the
   * form's mailto fallback.
   *
   * Left empty on purpose: no address is published. Every consumer treats an
   * empty value as "no address" — /contact and the contact form omit the
   * mailto sentence entirely, the API's error payload sends `mailto: null`, and
   * the legal pages fall back to the contact form alone. Setting a string here
   * is the only change needed to publish one again.
   */
  contactEmail: "",
  /** Date the legal pages took effect (YYYY-MM-DD). Update it when their text changes. */
  effectiveDate: "2026-12-05",
  /**
   * Flip to true only after a qualified person has reviewed the legal pages against what the
   * site really does. While false, the legal pages show a "draft" notice.
   */
  legalReviewed: false,
  /**
   * Logo shown in the header and footer: the lauren mark from the project's
   * own assets (the same one the README renders). `src/app/icon.png` is the
   * favicon, generated from it. See DEPLOYMENT.md, "Adding your logo".
   */
  logo: { src: "/logo.png", alt: "lauren-di logo", isPlaceholder: false },
  /**
   * Canonical site URL, no trailing slash: every canonical, og: and llms.txt
   * URL is built from it.
   *
   * Netlify serves this site at an origin root, so there is no sub-path
   * prefix and NEXT_PUBLIC_BASE_PATH stays unset. The mkdocs reference site
   * remains at lauren-framework.github.io/lauren-di; this is the site with the
   * version switcher, the raw-markdown endpoints and the MCP server.
   */
  siteUrl: "https://lauren-di.lauren-py.dev",
  /** The one command a first-time visitor types to get the project. */
  installCommand: "pip install lauren-di",
  /** Fence language for the install command and code samples (sh, python, rust, go, ...). */
  language: "python",
  /** Where the markdown lives in the repository (shown as the page source). */
  docsDir: "docs",
  /** MCP server name; resource URIs are `<name>://docs/<version>/<slug>`. */
  mcpName: "lauren-di",
  /** Runtime / toolchain support shown as a badge, e.g. "Python >=3.11" or "Rust 1.80+". Empty hides it. */
  runtimeSupport: "Python 3.10+",
  /**
   * Slugs used by the dedicated MCP tools and by in-page links. The API
   * reference is `docs/reference.md` (generated from `__all__`), and the
   * changelog is the repository's own `CHANGELOG.md`, served under this slug
   * by `docs-server.ts` rather than copied into `docs/`.
   */
  slugs: {
    gettingStarted: "getting-started",
    apiReference: "reference",
    changelog: "changelog",
  },
  /** Home page feature cards. Replace with the project's real selling points. */
  features: [
    {
      title: "Validate once, then dispatch",
      body: "compile() rejects a missing provider, a cycle, an ambiguous registration or a scope that would outlive its dependency. resolve() only dispatches, so a bad graph fails before your process serves a request.",
    },
    {
      title: "Scopes are a type, not a tag",
      body: "Scope.TRANSIENT < Scope.REQUEST < Scope.SINGLETON is load-bearing: a consumer may never outlive the instance it receives, and that ordering is enforced at compile time.",
    },
    {
      title: "Standard library only",
      body: "Zero runtime dependencies, PEP 561 typed, Python 3.10 – 3.14. A container small enough to read, and a stable error code on every exception.",
    },
  ],
} as const;

/**
 * Markdown shown in the home page's quickstart panel. Replace the second block
 * with the project's real smallest working example; keep it to one screen.
 */
export const QUICKSTART_MD = `
\`\`\`sh
${SITE.installCommand}
\`\`\`

\`\`\`python
import asyncio
from lauren_di import DIContainer, Scope, injectable

@injectable()
class Config:
    dsn = "sqlite:///app.db"

@injectable(scope=Scope.REQUEST)
class Repo:
    config: Config

async def main() -> None:
    container = DIContainer()
    container.register(Config)
    container.register(Repo)
    async with container.scope() as scope:
        repo = await scope.resolve(Repo)
        assert repo.config.dsn == "sqlite:///app.db"

asyncio.run(main())
\`\`\`

Nothing is printed: the example asserts, so a silent exit means the graph
resolved. Continue with [Getting started](/docs/latest/${SITE.slugs.gettingStarted}).
`;
