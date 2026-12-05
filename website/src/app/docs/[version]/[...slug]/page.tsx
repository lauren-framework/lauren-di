import type { Metadata } from "next";
import { DOC_VERSIONS } from "@/lib/docs-versions";
import { docPageSeo, nestedSlugs } from "@/lib/doc-view";
import { buildMetadata } from "@/lib/seo";
import { DocPageView } from "@/app/docs/[version]/[slug]/page";

interface NestedDocPageProps {
  params: Promise<{ version: string; slug: string[] }>;
}

/**
 * A documentation page that lives in a subdirectory of `docs/`:
 * /docs/<version>/<dir>/<page>.
 *
 * The documentation tree is served as it is written — `docs/guides/scopes.md`
 * is `/docs/<version>/guides/scopes` — because the repository's own gates
 * (the mkdocs nav, the docs contract, the PRDs) address pages by that path,
 * and a second, flattened spelling would be a copy that drifts. The page
 * itself renders <DocPageView> from the top-level route, so there is one
 * implementation of a documentation page, not two.
 */
export const dynamicParams = false;

/** Pre-renders every nested doc page (required for the static export). */
export function generateStaticParams() {
  return DOC_VERSIONS.flatMap((entry) =>
    nestedSlugs(entry.version).map((slug) => ({ version: entry.version, slug }))
  );
}

export async function generateMetadata({ params }: NestedDocPageProps): Promise<Metadata> {
  const { version, slug } = await params;
  return buildMetadata(docPageSeo(version, slug.join("/")));
}

export default async function NestedVersionedDocPage({ params }: NestedDocPageProps) {
  const { version, slug } = await params;
  return <DocPageView version={version} slug={slug.join("/")} />;
}
