#!/usr/bin/env node
/**
 * Phase 9 evidence: before/after screenshots for the same route, viewport and
 * device class.
 *
 *   node phase9-shots.mjs <after-url> <before-url>
 *
 * The two builds differ in exactly one file, `src/app/globals.css`: the `before`
 * build replaces `@source "../components/site"` with `@source not
 * "../components/site"` and omits the reduced-motion block. That reproduces the
 * original defect (the shell's utilities do not compile) without touching any
 * component, so a pixel difference between the pairs is attributable to the
 * fix and to nothing else. Serving them on two ports keeps the comparison
 * simultaneous and reversible.
 */
import { chromium } from "/root/python_projects/lauren-all/lauren-di/website/node_modules/playwright/index.mjs";
import { mkdirSync } from "node:fs";

const AFTER = (process.argv[2] ?? "http://localhost:3330").replace(/\/$/, "");
const BEFORE = (process.argv[3] ?? "http://localhost:3341").replace(/\/$/, "");
const OUT = "artifacts/mobile-friendly/09-testing/screenshots";

const VIEWPORTS = [
  { name: "320x568", width: 320, height: 568, cls: "mobile" },
  { name: "375x812", width: 375, height: 812, cls: "mobile" },
  { name: "390x844", width: 390, height: 844, cls: "mobile" },
  { name: "430x932", width: 430, height: 932, cls: "mobile" },
  { name: "768x1024", width: 768, height: 1024, cls: "tablet" },
  { name: "1024x768", width: 1024, height: 768, cls: "tablet" },
  { name: "1280x800", width: 1280, height: 800, cls: "desktop" },
  { name: "1440x900", width: 1440, height: 900, cls: "desktop" },
  { name: "1920x1080", width: 1920, height: 1080, cls: "desktop" },
];
const ROUTES = [
  ["home", "/"],
  ["docs-scopes", "/docs/0.1.0/guides/scopes"],
  ["docs-reference", "/docs/0.1.0/reference"],
  ["contact", "/contact"],
];

const browser = await chromium.launch();
for (const isAfter of [true, false]) {
  const side = isAfter ? "after" : "before";
  const BASE = isAfter ? AFTER : BEFORE;
  for (const vp of VIEWPORTS) {
    const dir = `${OUT}/${side}/${vp.cls}`;
    mkdirSync(dir, { recursive: true });
    const ctx = await browser.newContext({
      viewport: { width: vp.width, height: vp.height },
      isMobile: vp.width < 1024,
      hasTouch: vp.width < 1024,
    });
    const page = await ctx.newPage();
    for (const [name, path] of ROUTES) {
      await page.goto(BASE + path, { waitUntil: "networkidle" });
      await page.screenshot({ path: `${dir}/${name}-${vp.name}.png`, fullPage: false });
    }
    // Drawer open: the clearest single-frame proof of the width defect.
    // The header hamburger is `md:hidden`, so it exists only below 768px.
    if (vp.width < 768) {
      await page.goto(BASE + "/docs/0.1.0/getting-started", { waitUntil: "networkidle" });
      await page.getByRole("button", { name: /open navigation menu/i }).click();
      await page.waitForTimeout(500);
      await page.screenshot({ path: `${dir}/drawer-${vp.name}.png`, fullPage: false });
    }
    // Search dialog in a short landscape viewport.
    if (vp.name === "768x1024") {
      await page.setViewportSize({ width: 568, height: 320 });
      await page.keyboard.press("Escape");
      await page.waitForTimeout(300);
      await page.keyboard.press("Control+k");
      await page.waitForTimeout(700);
      await page.screenshot({ path: `${dir}/search-landscape-568x320.png`, fullPage: false });
    }
    await ctx.close();
  }
}
await browser.close();
console.log(`wrote before/after screenshots to ${OUT}`);
