import { SITE } from "@/site.config";
import { getDoc, isValidSlug, listDocSlugs, versionInfoOf } from "@/lib/docs-server";
import { LATEST_DOC_VERSION } from "@/lib/docs-versions";
import type { PageSeo } from "@/lib/seo";

/**
 * Slug lists and metadata input for the documentation routes.
 *
 * The markup lives in `src/app/docs/[version]/[slug]/page.tsx`, which is the
 * page's home route; the sibling catch-all (for pages in a `docs/`
 * subdirectory) imports that component rather than copying it, so a page
 * behaves identically wherever it sits in the tree. `docPageSeo` returns the
 * inputs to `buildMetadata` — each route calls the helper itself, so no page
 * can quietly lose an Open Graph field by not going through it.
 *
 * A slug is the page's path inside `docs/` without the extension, so the URL
 * mirrors the repository layout (`docs/guides/scopes.md` is
 * `/docs/<version>/guides/scopes`) and a reader can go from a URL to a file
 * without a lookup table. Next cannot express "one or more segments" in a
 * single static segment, so the two route files are the split.
 */

/** Slugs of one version whose path has exactly one segment (top-level pages). */
export function topLevelSlugs(version: string): string[] {
  return listDocSlugs(version).filter((slug) => !slug.includes("/") && slug !== "index");
}

/** Slugs of one version nested in a subdirectory, as segment arrays. */
export function nestedSlugs(version: string): string[][] {
  return listDocSlugs(version)
    .filter((slug) => slug.includes("/"))
    .map((slug) => slug.split("/"));
}

/** The page's metadata inputs, derived from its markdown source. */
export function docPageSeo(version: string, slug: string): PageSeo {
  const doc = getDoc(slug, version);
  if (!doc) {
    return {
      title: "Not found",
      description: `No such page in the ${SITE.name} ${version} documentation.`,
      path: `/docs/${version}/${slug}`,
      noindex: true,
    };
  }
  const archived = versionInfoOf(version)?.status === "archived";
  return {
    title: doc.title,
    description: doc.description || `${doc.title} — ${SITE.name} ${version} documentation.`,
    path: `/docs/${version}/${slug}`,
    type: "article",
    // An archived page canonicalises to its live counterpart when one exists.
    canonicalPath:
      archived && isValidSlug(slug, LATEST_DOC_VERSION)
        ? `/docs/${LATEST_DOC_VERSION}/${slug}`
        : undefined,
  };
}
