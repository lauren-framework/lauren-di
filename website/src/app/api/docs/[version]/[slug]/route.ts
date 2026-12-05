import type { NextRequest } from "next/server";
import { respondWithDoc } from "@/lib/raw-doc";

/**
 * The raw-markdown endpoint — the "copyable as markdown" source of every
 * documentation page. The behaviour is in `respondWithDoc`
 * (src/lib/raw-doc.ts), which the catch-all route for pages in a `docs/`
 * subdirectory calls too, so the two cannot answer differently.
 *
 *   GET /api/docs/<version>/<slug>       text/markdown page source
 *   GET /api/docs/<version>/<slug>.md    same (the .md suffix is optional)
 *   GET /api/docs/<version>/bundle.md    every page of the version, concatenated
 *   GET /api/docs/latest/<slug>.md       alias that resolves to the newest version
 *
 * A slug is the page's path inside `docs/` without the extension, so a page in
 * a subdirectory keeps its address: `docs/guides/scopes.md` is
 * /api/docs/<version>/guides/scopes.md.
 *
 * Query parameters:
 *   ?download=1  -> Content-Disposition: attachment (saves the file)
 *
 * The response is exactly the file content that backs /docs/<version>/<slug>
 * — no HTML, no rewriting — so humans and agents copy the same markdown that
 * ships in the repository.
 */

export const runtime = "nodejs";

export async function GET(
  request: NextRequest,
  context: { params: Promise<{ version: string; slug: string }> }
) {
  const { version, slug } = await context.params;
  return respondWithDoc(request, version, [slug]);
}
