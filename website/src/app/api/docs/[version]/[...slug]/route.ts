import type { NextRequest } from "next/server";
import { respondWithDoc } from "@/lib/raw-doc";

/**
 * Raw markdown for a page in a subdirectory of `docs/`:
 * /api/docs/<version>/<dir>/<page>[.md].
 *
 * A page keeps the address it has in the repository, so
 * `docs/guides/scopes.md` is /api/docs/<version>/guides/scopes.md. Both routes
 * call `respondWithDoc` (src/lib/raw-doc.ts), so they answer identically; see
 * the top-level route file for the endpoint's contract.
 */
export const runtime = "nodejs";

export async function GET(
  request: NextRequest,
  context: { params: Promise<{ version: string; slug: string[] }> }
) {
  const { version, slug } = await context.params;
  return respondWithDoc(request, version, slug);
}
