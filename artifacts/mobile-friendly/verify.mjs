#!/usr/bin/env node
/**
 * Focused verification of the candidate findings from Phase 1.
 *   node artifacts/mobile-friendly/verify.mjs <base-url>
 */
import { chromium, devices } from "/root/python_projects/lauren-all/lauren-di/website/node_modules/playwright/index.mjs";

const BASE = (process.argv[2] ?? "http://localhost:3320").replace(/\/$/, "");
const out = (id, v) => console.log(`${id}: ${JSON.stringify(v)}`);

const browser = await chromium.launch();
const ctx = await browser.newContext({ ...devices["iPhone 12"], viewport: { width: 375, height: 812 }, isMobile: true, hasTouch: true });
const page = await ctx.newPage();
const errs = [];
page.on("console", (m) => m.type() === "error" && errs.push(m.text().slice(0, 160)));
page.on("requestfailed", (r) => errs.push(`FAILED ${r.url().slice(0, 120)}`));
page.on("response", (r) => { if (r.status() >= 400) errs.push(`${r.status()} ${r.url().slice(0, 120)}`); });

// ---- 1. Header geometry (sticky h-14 = 56px expected)
await page.goto(`${BASE}/docs/0.1.0/guides/scopes`, { waitUntil: "networkidle" });
await page.waitForTimeout(400);
out("header", await page.evaluate(() => {
  const hs = [...document.querySelectorAll("header")];
  return hs.map((h) => {
    const r = h.getBoundingClientRect();
    return { h: Math.round(r.height), top: Math.round(r.top), pos: getComputedStyle(h).position, cls: h.className.slice(0, 50) };
  });
}));
out("headerInner", await page.evaluate(() => {
  const inner = document.querySelector("header > div");
  const r = inner.getBoundingClientRect();
  return { h: Math.round(r.height), pad: getComputedStyle(inner).padding };
}));

// ---- 2. Search dialog: does it exceed the viewport?
await page.locator('button[aria-label="Search documentation"]').tap();
await page.waitForTimeout(700);
out("searchDialog", await page.evaluate(() => {
  const d = document.querySelector('[role="dialog"]');
  if (!d) return null;
  const r = d.getBoundingClientRect();
  const input = d.querySelector("input");
  const ir = input?.getBoundingClientRect();
  const top = Math.round(r.top), bottom = Math.round(r.bottom);
  return {
    vh: window.innerHeight, vw: window.innerWidth,
    dialog: { top, bottom, h: Math.round(r.height), left: Math.round(r.left), right: Math.round(r.right) },
    input: ir ? { top: Math.round(ir.top), bottom: Math.round(ir.bottom) } : null,
    inputVisible: ir ? ir.top >= 0 && ir.bottom <= window.innerHeight : null,
    overflowsTop: top < 0,
    overflowsBottom: bottom > window.innerHeight,
    // is the list scrollable, or does the dialog itself just get cut off?
    listOverflowY: (() => {
      const l = d.querySelector("[cmdk-list]") || d.querySelector("div[role='listbox']");
      if (!l) return null;
      return { h: Math.round(l.clientHeight), scrollH: Math.round(l.scrollHeight), cssMaxH: getComputedStyle(l).maxHeight };
    })(),
  };
}));
await page.keyboard.press("Escape");
await page.waitForTimeout(300);

// Type into the search and see whether results are reachable
await page.locator('button[aria-label="Search documentation"]').tap();
await page.waitForTimeout(500);
await page.keyboard.type("scope");
await page.waitForTimeout(700);
out("searchAfterType", await page.evaluate(() => {
  const d = document.querySelector('[role="dialog"]');
  const r = d.getBoundingClientRect();
  const input = d.querySelector("input").getBoundingClientRect();
  const opts = [...d.querySelectorAll("[role='option']")];
  return {
    dialogTop: Math.round(r.top), dialogBottom: Math.round(r.bottom),
    inputTop: Math.round(input.top), inputBottom: Math.round(input.bottom),
    inputOnScreen: input.top >= 0,
    options: opts.length,
    firstOptionVisible: opts[0] ? opts[0].getBoundingClientRect().top < window.innerHeight : null,
  };
}));
await page.keyboard.press("Escape");
await page.waitForTimeout(300);

// ---- 3. Anchor scrolling
await page.goto(`${BASE}/docs/0.1.0/guides/scopes`, { waitUntil: "networkidle" });
const headingIds = await page.evaluate(() =>
  [...document.querySelectorAll("main h1,h2,h3")].slice(0, 12).map((h) => ({ id: h.id, text: h.textContent?.trim().slice(0, 28) }))
);
out("headings", headingIds);
const target = headingIds.find((h) => h.id)?.id;
if (target) {
  await page.goto(`${BASE}/docs/0.1.0/guides/scopes#${target}`, { waitUntil: "networkidle" });
  await page.waitForTimeout(900);
  out("anchor", await page.evaluate((id) => {
    const el = document.getElementById(id);
    const hdr = document.querySelector("header").getBoundingClientRect();
    const r = el.getBoundingClientRect();
    return {
      id, targetTop: Math.round(r.top), headerBottom: Math.round(hdr.bottom),
      // covered means the heading is behind the sticky header
      covered: r.top < hdr.bottom,
      coveredPx: Math.max(0, Math.round(hdr.bottom - r.top)),
    };
  }, target));
}

// ---- 4. Menu / dropdown geometry
await page.locator('button[aria-label="More copy options"]').tap();
await page.waitForTimeout(500);
out("copyMenu", await page.evaluate(() => {
  const m = document.querySelector('[role="menu"]');
  const r = m.getBoundingClientRect();
  return {
    left: Math.round(r.left), right: Math.round(r.right), top: Math.round(r.top), bottom: Math.round(r.bottom),
    vw: window.innerWidth, vh: window.innerHeight,
    items: [...m.querySelectorAll('[role="menuitem"]')].map((i) => {
      const b = i.getBoundingClientRect();
      return { text: i.textContent?.trim().slice(0, 22), h: Math.round(b.height), w: Math.round(b.width) };
    }),
  };
}));
await page.keyboard.press("Escape");

// ---- 5. Code block horizontal scrolling + whether there is any affordance
await page.goto(`${BASE}/docs/0.1.0/getting-started`, { waitUntil: "networkidle" });
await page.waitForTimeout(400);
out("codeBlocks", await page.evaluate(() => {
  return [...document.querySelectorAll("pre")].slice(0, 6).map((p) => {
    const r = p.getBoundingClientRect();
    const cs = getComputedStyle(p);
    return {
      w: Math.round(r.clientWidth), scrollW: Math.round(p.scrollWidth),
      scrolls: p.scrollWidth > p.clientWidth + 1,
      overflowX: cs.overflowX,
      // does the wrapper clip or is the code just cut with no scrollbar?
      inViewport: r.right <= window.innerWidth + 1,
    };
  });
}));

// ---- 6. Tables
out("tables", await page.evaluate(() => {
  return [...document.querySelectorAll("table")].slice(0, 4).map((t) => {
    const wrap = t.parentElement;
    const cs = getComputedStyle(wrap);
    return {
      tableW: Math.round(t.scrollWidth), wrapW: Math.round(wrap.clientWidth),
      overflowX: cs.overflowX, scrolls: wrap.scrollWidth > wrap.clientWidth,
    };
  });
}));

// ---- 7. Contact form + real keyboard emulation via visualViewport
await page.goto(`${BASE}/contact`, { waitUntil: "networkidle" });
await page.waitForTimeout(400);
// Emulate the Android keyboard: viewport shrinks. Playwright can resize the viewport.
await page.locator("#contact-message").tap();
await page.waitForTimeout(300);
await page.setViewportSize({ width: 375, height: 476 }); // 812 - 336 keyboard
await page.waitForTimeout(500);
out("keyboardMessage", await page.evaluate(() => {
  const el = document.querySelector("#contact-message");
  const r = el.getBoundingClientRect();
  const submit = document.querySelector("button[type='submit']").getBoundingClientRect();
  return {
    vh: window.innerHeight,
    fieldTop: Math.round(r.top), fieldBottom: Math.round(r.bottom),
    fieldVisible: r.top >= 0 && r.bottom <= window.innerHeight,
    submitTop: Math.round(submit.top), submitBottom: Math.round(submit.bottom),
    submitVisible: submit.top >= 0 && submit.bottom <= window.innerHeight,
    scrollY: Math.round(window.scrollY),
  };
}));
await page.setViewportSize({ width: 375, height: 812 });

// ---- 8. Focus visibility: is there a visible focus ring on key controls?
await page.goto(`${BASE}/`, { waitUntil: "networkidle" });
out("focusRing", await page.evaluate(() => {
  const results = [];
  for (const sel of ['button[aria-label="Open navigation menu"]', 'button[aria-label="Search documentation"]', 'button[aria-label="Toggle theme"]']) {
    const el = document.querySelector(sel);
    if (!el) continue;
    el.focus();
    const cs = getComputedStyle(el);
    results.push({ sel: sel.slice(0, 40), outlineW: cs.outlineWidth, outlineStyle: cs.outlineStyle, boxShadow: cs.boxShadow.slice(0, 30) });
  }
  return results;
}));

// ---- 9. Landscape phone (short viewport)
await page.setViewportSize({ width: 812, height: 375 });
await page.goto(`${BASE}/docs/0.1.0/guides/scopes`, { waitUntil: "networkidle" });
await page.waitForTimeout(400);
out("landscape", await page.evaluate(() => ({
  vh: window.innerHeight, vw: window.innerWidth,
  docScrollW: document.documentElement.scrollWidth,
  horizontalOverflow: document.documentElement.scrollWidth > window.innerWidth + 1,
  headerH: Math.round(document.querySelector("header").getBoundingClientRect().height),
})));

// ---- 10. What causes the redirect loop seen earlier?
await page.setViewportSize({ width: 375, height: 812 });
errs.length = 0;
await page.goto(`${BASE}/docs/0.1.0/reference`, { waitUntil: "networkidle" });
await page.waitForTimeout(1500);
out("errors", [...new Set(errs)].slice(0, 12));

await browser.close();
