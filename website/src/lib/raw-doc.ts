import type { NextRequest } from "next/server";
import { NextResponse } from "next/server";
import { SITE } from "@/site.config";
import { DOC_VERSIONS, getDocBundle, getRawDoc, isValidSlug, resolveVersion } from "@/lib/docs-server";

/**
 * The raw-markdown endpoint's implementation, shared by its two routes: the
 * top-level `/api/docs/<version>/<slug>` and the catch-all
 * `/api/docs/<version>/<slug>/<slug>...` for a page in a `docs/` subdirectory.
 * Next does not allow a route file to export anything but handlers, so the
 * body lives here and only the handler lives in each route.
 *
 * See the top-level route file for the endpoint's contract.
 */

const CORS_HEADERS: Record<string, string> = {
  "Access-Control-Allow-Origin": "*",
};

function markdownResponse(
  body: string,
  filename: string,
  version: string,
  download: boolean
): NextResponse {
  return new NextResponse(body, {
    status: 200,
    headers: {
      "Content-Type": "text/markdown; charset=utf-8",
      "Content-Disposition": `${download ? "attachment" : "inline"}; filename="${filename}"`,
      "Cache-Control": "public, max-age=60, stale-while-revalidate=300",
      "X-Docs-Version": version,
      ...CORS_HEADERS,
    },
  });
}

function notFound(message: string, requested: string): NextResponse {
  return NextResponse.json(
    {
      error: message,
      requested,
      versions: DOC_VERSIONS.map((info) => ({
        version: info.version,
        status: info.status,
      })),
      hint: "GET /api/docs lists the metadata map; GET /api/docs/<version>/bundle.md returns every page concatenated.",
    },
    { status: 404, headers: CORS_HEADERS }
  );
}

/** Serve one raw page, or a whole version's bundle, from its path segments. */
export function respondWithDoc(
  request: NextRequest,
  rawVersion: string,
  slugSegments: string[]
): NextResponse {
  const version = resolveVersion(rawVersion);
  if (!version) {
    return notFound(`Unknown documentation version '${rawVersion}'`, rawVersion);
  }
  const download = request.nextUrl.searchParams.get("download") === "1";
  const requested = slugSegments.join("/");
  const slug = requested.replace(/\.md$/, "");

  if (slug === "bundle") {
    const bundle = getDocBundle(version);
    if (!bundle) {
      return notFound(`No documentation pages for version '${version}'`, rawVersion);
    }
    return markdownResponse(bundle, `${SITE.name}-docs-${version}.md`, version, download);
  }

  if (!isValidSlug(slug, version)) {
    return notFound(`Unknown documentation page '${slug}' in version ${version}`, `${version}/${requested}`);
  }
  const raw = getRawDoc(slug, version);
  if (raw === null) {
    return notFound(
      `Documentation source for '${slug}' (${version}) is missing on disk`,
      `${version}/${requested}`
    );
  }
  const leaf = slug.slice(slug.lastIndexOf("/") + 1);
  return markdownResponse(raw, `${leaf}.md`, version, download);
}
