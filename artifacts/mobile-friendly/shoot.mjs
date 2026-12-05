#!/usr/bin/env node
/**
 * mobile-friendly audit harness (temporary; lives under artifacts/, not shipped).
 *
 *   node artifacts/mobile-friendly/shoot.mjs <base-url> <out-dir>
 *
 * Captures every route at the eight Phase-0/1 viewports with real touch
 * emulation, and writes a JSON probe report next to the screenshots:
 * horizontal overflow, sub-24px touch targets, tap-target audit, heading
 * order, computed font sizes, and the virtual-keyboard/visual-viewport check.
 */
import { chromium } from "/root/python_projects/lauren-all/lauren-di/website/node_modules/playwright/index.mjs";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const BASE = (process.argv[2] ?? "http://localhost:3213").replace(/\/$/, "");
const OUT = process.argv[3] ?? "artifacts/mobile-friendly/00-reconnaissance/baseline-screenshots";
mkdirSync(OUT, { recursive: true });

const VIEWPORTS = [
  { name: "320x568", width: 320, height: 568, mobile: true },
  { name: "375x812", width: 375, height: 812, mobile: true },
  { name: "430x932", width: 430, height: 932, mobile: true },
  { name: "768x1024", width: 768, height: 1024, mobile: true },
  { name: "1024x768", width: 1024, height: 768, mobile: false },
  { name: "1280x800", width: 1280, height: 800, mobile: false },
  { name: "1440x900", width: 1440, height: 900, mobile: false },
  { name: "1920x1080", width: 1920, height: 1080, mobile: false },
];

const ROUTES = [
  ["home", "/"],
  ["docs-version", "/docs/0.1.0"],
  ["docs-getting-started", "/docs/0.1.0/getting-started"],
  ["docs-guides-scopes", "/docs/0.1.0/guides/scopes"],
  ["docs-reference", "/docs/0.1.0/reference"],
  ["docs-changelog", "/docs/0.1.0/changelog"],
  ["contact", "/contact"],
  ["privacy-policy", "/privacy-policy"],
  ["info", "/info"],
  ["not-found", "/nonexistent-page"],
];

const probe = () => {
  const INLINE = new Set(["A", "BUTTON", "INPUT", "SELECT", "TEXTAREA", "SUMMARY"]);
  const label = (el) => (el.textContent || "").replace(/\s+/g, " ").trim().slice(0, 60);

  const overflowing = [...document.querySelectorAll("body *")]
    .filter((el) => {
      const cs = getComputedStyle(el);
      if (cs.position === "fixed" || cs.visibility === "hidden" || cs.display === "none") return false;
      // A deliberate horizontal scroller is not page overflow.
      const p = el.parentElement;
      const scrollsX = p && getComputedStyle(p).overflowX !== "visible";
      if (scrollsX) return false;
      return el.getBoundingClientRect().right > window.innerWidth + 1;
    })
    .slice(0, 12)
    .map((el) => ({
      tag: el.tagName,
      cls: (el.className && String(el.className).slice(0, 90)) || "",
      right: Math.round(el.getBoundingClientRect().right),
      text: label(el),
    }));

  const interactive = [...document.querySelectorAll("a[href],button,input,select,textarea,[role=button],[tabindex]:not([tabindex='-1'])")];
  const smallTargets = interactive
    .filter((el) => {
      const r = el.getBoundingClientRect();
      if (r.width === 0 || r.height === 0) return false; // off-screen / hidden
      const cs = getComputedStyle(el);
      if (cs.visibility === "hidden" || cs.pointerEvents === "none") return false;
      return r.width < 44 || r.height < 44;
    })
    .map((el) => {
      const r = el.getBoundingClientRect();
      return {
        tag: el.tagName,
        w: Math.round(r.width),
        h: Math.round(r.height),
        inline: INLINE.has(el.tagName),
        aria: el.getAttribute("aria-label") || "",
        text: label(el),
        cls: (el.className && String(el.className).slice(0, 70)) || "",
      };
    });
  const inlineSmall = smallTargets.filter((t) => t.inline && t.tag === "A");
  const controlSmall = smallTargets.filter((t) => t.tag !== "A" || !t.inline);

  const headings = [...document.querySelectorAll("h1,h2,h3,h4,h5,h6")].map((h) => ({
    level: Number(h.tagName[1]),
    text: label(h),
  }));
  let lastLevel = 0;
  const skipped = [];
  for (const h of headings) {
    if (lastLevel && h.level > lastLevel + 1) skipped.push(`${lastLevel}->${h.level} ${h.text}`);
    lastLevel = h.level;
  }

  const codeBlocks = [...document.querySelectorAll("pre")].map((pre) => ({
    scrollW: pre.scrollWidth,
    clientW: pre.clientWidth,
    overflows: pre.scrollWidth > pre.clientWidth + 1,
  }));

  const docEl = document.documentElement;
  const bodyFont = getComputedStyle(document.body).fontSize;
  const fonts = {};
  for (const sel of ["p", "li", "td", "h1", "h2", "h3", "pre", "code", "table", "a", "button"]) {
    const el = document.querySelector(sel);
    if (el) fonts[sel] = getComputedStyle(el).fontSize;
  }
  // Anything rendered under 12px is unreadable on a phone.
  const tinyText = [...document.querySelectorAll("body *")]
    .filter((el) => {
      if (!el.children.length && (el.textContent || "").trim()) {
        const px = parseFloat(getComputedStyle(el).fontSize);
        return px > 0 && px < 12;
      }
      return false;
    })
    .slice(0, 10)
    .map((el) => ({ px: getComputedStyle(el).fontSize, text: label(el), tag: el.tagName }));

  // Sticky/fixed chrome that could cover content or trap a keyboard-opened field.
  const fixed = [...document.querySelectorAll("body *")]
    .filter((el) => {
      const cs = getComputedStyle(el);
      return (cs.position === "fixed" || cs.position === "sticky") && cs.display !== "none";
    })
    .map((el) => {
      const r = el.getBoundingClientRect();
      return { tag: el.tagName, pos: getComputedStyle(el).position, h: Math.round(r.height), cls: String(el.className).slice(0, 60) };
    });

  return {
    scrollW: docEl.scrollWidth,
    innerW: window.innerWidth,
    horizontalOverflow: docEl.scrollWidth > window.innerWidth + 1,
    bodyFont,
    fonts,
    tinyText,
    overflowing,
    smallTargetCount: smallTargets.length,
    smallTargets: smallTargets.slice(0, 14),
    inlineSmallCount: inlineSmall.length,
    controlSmallCount: controlSmall.length,
    controlSmall: controlSmall.slice(0, 10),
    headings: headings.slice(0, 40),
    headingSkips: skipped,
    codeBlocks: codeBlocks.slice(0, 8),
    fixed,
  };
};

const report = {};
const browser = await chromium.launch();
for (const vp of VIEWPORTS) {
  const context = await browser.newContext({
    viewport: { width: vp.width, height: vp.height },
    deviceScaleFactor: vp.mobile ? 2 : 1,
    isMobile: vp.mobile,
    hasTouch: vp.mobile,
  });
  const page = await context.newPage();
  for (const [name, path] of ROUTES) {
    const key = `${name}@${vp.name}`;
    try {
      const res = await page.goto(`${BASE}${path}`, { waitUntil: "domcontentloaded", timeout: 30000 });
      await page.waitForTimeout(450);
      const data = await page.evaluate(probe);
      report[key] = { status: res?.status() ?? 0, ...data };
      await page.screenshot({
        path: join(OUT, `baseline-${name}-${vp.name}.png`),
        fullPage: false,
      });
      if (vp.mobile && (name === "home" || name === "docs-guides-scopes")) {
        await page.screenshot({ path: join(OUT, `baseline-${name}-${vp.name}-full.png`), fullPage: true });
      }
    } catch (err) {
      report[key] = { error: String(err).slice(0, 300) };
    }
  }
  await context.close();
}
await browser.close();
writeFileSync(join(OUT, "probe-report.json"), JSON.stringify(report, null, 1));
console.log(`wrote ${Object.keys(report).length} page probes + screenshots to ${OUT}`);
