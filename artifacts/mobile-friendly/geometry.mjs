#!/usr/bin/env node
/** Precise geometry probe: viewport meta, root font size, header, sheet width. */
import { chromium, devices } from "/root/python_projects/lauren-all/lauren-di/website/node_modules/playwright/index.mjs";

const BASE = (process.argv[2] ?? "http://localhost:3320").replace(/\/$/, "");
const out = (id, v) => console.log(`${id}: ${JSON.stringify(v)}`);
const browser = await chromium.launch();
const ctx = await browser.newContext({ ...devices["iPhone 12"], viewport: { width: 375, height: 812 }, isMobile: true, hasTouch: true, deviceScaleFactor: 3 });
const page = await ctx.newPage();

await page.goto(`${BASE}/docs/0.1.0/guides/scopes`, { waitUntil: "networkidle" });
await page.waitForTimeout(500);

out("env", await page.evaluate(() => ({
  innerW: window.innerWidth,
  innerH: window.innerHeight,
  clientW: document.documentElement.clientWidth,
  dpr: window.devicePixelRatio,
  visualScale: window.visualViewport?.scale,
  visualW: window.visualViewport?.width,
  viewportMeta: document.querySelector('meta[name="viewport"]')?.getAttribute("content") ?? null,
  htmlFontSize: getComputedStyle(document.documentElement).fontSize,
  bodyFontSize: getComputedStyle(document.body).fontSize,
  htmlW: document.documentElement.getBoundingClientRect().width,
})));

out("headerDetail", await page.evaluate(() => {
  const h = document.querySelector("header");
  const inner = h.firstElementChild;
  const cs = getComputedStyle(inner);
  const btn = h.querySelector("button[aria-label='Open navigation menu']");
  return {
    headerRect: { h: Math.round(h.getBoundingClientRect().height), w: Math.round(h.getBoundingClientRect().width) },
    innerRect: { h: Math.round(inner.getBoundingClientRect().height), w: Math.round(inner.getBoundingClientRect().width) },
    innerHeightCss: cs.height, innerMinHeight: cs.minHeight, innerDisplay: cs.display, innerAlign: cs.alignItems,
    innerClass: inner.className,
    btnRect: btn ? { w: Math.round(btn.getBoundingClientRect().width), h: Math.round(btn.getBoundingClientRect().height) } : null,
    // resolve 3.5rem and 14 * 0.25rem
    spacingVar: getComputedStyle(document.documentElement).getPropertyValue("--spacing"),
  };
}));

// Sheet: measure after the animation has certainly finished.
await page.locator('button[aria-label="Open navigation menu"]').tap();
await page.waitForTimeout(1500);
out("hamburgerSheet", await page.evaluate(() => {
  const d = document.querySelector('[role="dialog"]');
  if (!d) return null;
  const r = d.getBoundingClientRect();
  const cs = getComputedStyle(d);
  const links = [...d.querySelectorAll("nav a")].map((a) => {
    const b = a.getBoundingClientRect();
    return { text: a.textContent?.trim().slice(0, 18), w: Math.round(b.width), h: Math.round(b.height) };
  });
  return {
    rect: { x: Math.round(r.x), w: Math.round(r.width), h: Math.round(r.height) },
    cssWidth: cs.width, maxWidth: cs.maxWidth, transform: cs.transform,
    links,
    // Does the drawer sit on top of content with no scrim visible?
    overlayPresent: !!document.querySelector("[data-slot='sheet-overlay']"),
  };
}));
await page.keyboard.press("Escape");
await page.waitForTimeout(600);

// Real heading anchor test
const ids = await page.evaluate(() => [...document.querySelectorAll("article h2, article h3")].slice(0, 6).map((h) => h.id));
out("articleHeadingIds", ids);
if (ids[2]) {
  await page.goto(`${BASE}/docs/0.1.0/guides/scopes#${ids[2]}`, { waitUntil: "networkidle" });
  await page.waitForTimeout(1200);
  out("anchorReal", await page.evaluate((id) => {
    const el = document.getElementById(id);
    const hdr = document.querySelector("header").getBoundingClientRect();
    const r = el.getBoundingClientRect();
    return { id, top: Math.round(r.top), headerBottom: Math.round(hdr.bottom), coveredPx: Math.max(0, Math.round(hdr.bottom - r.top)), gap: Math.round(r.top - hdr.bottom), scrollY: Math.round(window.scrollY) };
  }, ids[2]));
}

// Search dialog exact geometry, plus whether the page behind scrolls
await page.goto(`${BASE}/docs/0.1.0/guides/scopes`, { waitUntil: "networkidle" });
await page.waitForTimeout(400);
await page.locator('button[aria-label="Search documentation"]').tap();
await page.waitForTimeout(1200);
out("searchExact", await page.evaluate(() => {
  const d = document.querySelector('[role="dialog"]');
  const r = d.getBoundingClientRect();
  const input = d.querySelector("input");
  const ir = input.getBoundingClientRect();
  const list = d.querySelector("[cmdk-list]") ?? d.querySelector("[role='listbox']");
  const lr = list?.getBoundingClientRect();
  const cs = getComputedStyle(d);
  return {
    vh: window.innerHeight,
    dialog: { top: Math.round(r.top), bottom: Math.round(r.bottom), h: Math.round(r.height), w: Math.round(r.width) },
    cssTop: cs.top, cssTransform: cs.transform, cssMaxHeight: cs.maxHeight, cssHeight: cs.height,
    input: { top: Math.round(ir.top), bottom: Math.round(ir.bottom), h: Math.round(ir.height) },
    inputOffscreen: ir.bottom < 0,
    list: lr ? { top: Math.round(lr.top), bottom: Math.round(lr.bottom), h: Math.round(lr.height), maxH: getComputedStyle(list).maxHeight } : null,
    bodyScrollLocked: document.body.style.overflow,
    canScrollDialog: d.scrollHeight > d.clientHeight,
  };
}));
await browser.close();
