import { ImageResponse } from "next/og";
import { SITE } from "@/site.config";
import logoDataUri from "./logo-data-uri";

/**
 * The default Open Graph / Twitter card, served at /og.png (1200x630 PNG) and generated at build
 * time from the site name, tagline and logo. A real `.png` path (not Next's extension-less
 * `opengraph-image` convention) so static hosts send `Content-Type: image/png`, which crawlers
 * check. To use a designed image instead, delete this folder and put a 1200x630 PNG at
 * `website/public/og.png` — see DEPLOYMENT.md.
 */
export const dynamic = "force-static";

const size = { width: 1200, height: 630 };

export function GET() {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          alignItems: "center",
          padding: 80,
          background: "linear-gradient(135deg, #fff7ed 0%, #ffffff 60%)",
          color: "#18181b",
        }}
      >
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={logoDataUri}
          alt=""
          width={200}
          height={200}
          style={{ marginRight: 64, flexShrink: 0 }}
        />
        <div style={{ display: "flex", flexDirection: "column" }}>
          <div style={{ fontSize: 84, fontWeight: 800, letterSpacing: -2 }}>{SITE.name}</div>
          <div style={{ fontSize: 38, color: "#52525b", marginTop: 16, maxWidth: 760 }}>
            {SITE.tagline}
          </div>
        </div>
      </div>
    ),
    size
  );
}
