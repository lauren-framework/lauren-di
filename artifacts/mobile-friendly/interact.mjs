#!/usr/bin/env node
/**
 * Phase 1 interaction interrogation for lauren-di's documentation website.
 *   node artifacts/mobile-friendly/interact.mjs <base-url> <out-dir>
 *
 * Drives the real app at 375x812 with touch emulation: opens every drawer,
 * dialog, dropdown and menu, focusses each text field with a simulated
 * keyboard (visual viewport shrunk by ~330px), and records what it observes.
 */
import { chromium, devices } from "/root/python_projects/lauren-all/lauren-di/website/node_modules/playwright/index.mjs";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const BASE = (process.argv[2] ?? "http://localhost:3320").replace(/\/$/, "");
const OUT = process.argv[3] ?? "artifacts/mobile-friendly/01-interrogation/screenshots";
mkdirSync(OUT, { recursive: true });

const findings = [];
function record(id, note, extra = {}) {
  findings.push({ id, note, ...extra });
  console.log(`[${id}] ${note}`);
}

const browser = await chromium.launch();
const context = await browser.newContext({
  ...devices["iPhone 12"],
  viewport: { width: 375, height: 812 },
  isMobile: true,
  hasTouch: true,
  deviceScaleFactor: 3,
});
const page = await context.newPage();
const consoleErrors = [];
page.on("console", (m) => m.type() === "error" && consoleErrors.push(m.text().slice(0, 200)));
page.on("pageerror", (e) => consoleErrors.push(String(e).slice(0, 200)));

const shot = (n) => page.screenshot({ path: join(OUT, `${n}.png`) });
const box = async (sel) => {
  const el = page.locator(sel).first();
  if ((await el.count()) === 0) return null;
  return await el.boundingBox();
};

// ---------------------------------------------------------------- 1. header
await page.goto(`${BASE}/docs/0.1.0/guides/scopes`, { waitUntil: "networkidle" });
await page.waitForTimeout(300);
await shot("01A-doc-375-initial");

const hamburger = await box('button[aria-label="Open navigation menu"]');
record("probe-hamburger-size", `hamburger ${hamburger?.width}x${hamburger?.height}`, hamburger);

// Open the hamburger drawer.
await page.locator('button[aria-label="Open navigation menu"]').tap();
await page.waitForTimeout(500);
await shot("01B-hamburger-drawer");
const drawerLinks = await page.locator('[role="dialog"] a').allTextContents();
record("probe-hamburger-links", `drawer links: ${JSON.stringify(drawerLinks.map((s) => s.trim()))}`);
// Are the docs pages reachable from the hamburger drawer? (Only 4 links expected.)
const drawerBox = await box('[role="dialog"]');
record("probe-hamburger-drawer-box", `drawer box ${JSON.stringify(drawerBox)}`);
await page.keyboard.press("Escape");
await page.waitForTimeout(400);

// ------------------------------------------------------------ 2. docs drawer
const browse = await box('button:has-text("Browse documentation")');
record("probe-browse-size", `browse-documentation ${browse?.width}x${browse?.height}`, browse);
await page.locator('button:has-text("Browse documentation")').tap();
await page.waitForTimeout(500);
await shot("01C-docs-drawer");
const sidebarLinks = await page.locator('[role="dialog"] nav a').count();
record("probe-docs-drawer-links", `docs drawer nav links: ${sidebarLinks}`);
// Inside the drawer, is the version switcher reachable and is the list scrollable?
const scroll = await page.evaluate(() => {
  const d = document.querySelector('[role="dialog"]');
  if (!d) return null;
  const scroller = [...d.querySelectorAll("*")].find((el) => {
    const cs = getComputedStyle(el);
    return (cs.overflowY === "auto" || cs.overflowY === "scroll") && el.scrollHeight > el.clientHeight;
  });
  return {
    dialogH: d.getBoundingClientRect().height,
    viewportH: window.innerHeight,
    scroller: scroller ? { h: scroller.clientHeight, scrollH: scroller.scrollHeight } : null,
  };
});
record("probe-docs-drawer-scroll", `docs drawer geometry ${JSON.stringify(scroll)}`, scroll);
// Does it fit without the last link being cut off?
await shot("01D-docs-drawer-bottom");
await page.keyboard.press("Escape");
await page.waitForTimeout(400);

// ------------------------------------------------------- 3. search dialog
const searchBox = await box('button[aria-label="Search documentation"]');
record("probe-search-size", `search button ${searchBox?.width}x${searchBox?.height}`, searchBox);
await page.locator('button[aria-label="Search documentation"]').tap();
await page.waitForTimeout(600);
await shot("01E-search-dialog");
const cmd = await page.evaluate(() => {
  const d = document.querySelector('[role="dialog"]');
  const input = d?.querySelector("input");
  const list = d?.querySelector("[cmdk-list]") ?? d?.querySelector("div[role='listbox']");
  return {
    dialog: d ? d.getBoundingClientRect().toJSON() : null,
    input: input ? input.getBoundingClientRect().toJSON() : null,
    list: list ? list.getBoundingClientRect().toJSON() : null,
    inputFont: input ? getComputedStyle(input).fontSize : null,
    viewportH: window.innerHeight,
  };
});
record("probe-search-dialog-geometry", `search dialog ${JSON.stringify(cmd)}`, cmd);
await page.keyboard.type("scop");
await page.waitForTimeout(500);
await shot("01F-search-results");
const results = await page.locator('[role="option"]').count();
record("probe-search-results", `${results} results for "scop"`);
await page.keyboard.press("Escape");
await page.waitForTimeout(300);

// ---------------------------------------------- 4. copy-page dropdown menu
await page.locator('button[aria-label="More copy options"]').tap();
await page.waitForTimeout(400);
await shot("01G-copy-menu");
const menuItems = await page.evaluate(() => {
  const m = document.querySelector('[role="menu"]');
  if (!m) return null;
  const items = [...m.querySelectorAll('[role="menuitem"]')].map((i) => {
    const r = i.getBoundingClientRect();
    return { text: i.textContent?.trim().slice(0, 30), w: Math.round(r.width), h: Math.round(r.height) };
  });
  return { rect: m.getBoundingClientRect().toJSON(), items };
});
record("probe-copy-menu", `copy menu ${JSON.stringify(menuItems)}`, menuItems);
await page.keyboard.press("Escape");
await page.waitForTimeout(300);

// ----------------------------------------- 5. version switcher (compact)
await page.locator('button[aria-label^="Documentation version:"]:visible').first().tap();
await page.waitForTimeout(400);
await shot("01H-version-menu");
const verMenu = await page.evaluate(() => {
  const m = document.querySelector('[role="menu"]');
  if (!m) return null;
  const r = m.getBoundingClientRect();
  return {
    w: Math.round(r.width), h: Math.round(r.height),
    left: Math.round(r.left), right: Math.round(r.right),
    viewportW: window.innerWidth,
    offscreen: r.left < -1 || r.right > window.innerWidth + 1,
    items: [...m.querySelectorAll('[role="menuitem"]')].map((i) => Math.round(i.getBoundingClientRect().height)),
  };
});
record("probe-version-menu", `version menu ${JSON.stringify(verMenu)}`, verMenu);
await page.keyboard.press("Escape");
await page.waitForTimeout(300);

// ------------------------------- 6. virtual keyboard over the contact form
await page.goto(`${BASE}/contact`, { waitUntil: "networkidle" });
await page.waitForTimeout(400);
await shot("01I-contact-375");

// Simulate the keyboard by shrinking the visual viewport, as Android Chrome does.
const keyboard = async (sel, label) => {
  await page.locator(sel).tap();
  await page.waitForTimeout(250);
  const before = await page.evaluate((s) => {
    const el = document.querySelector(s);
    const r = el.getBoundingClientRect();
    return { top: Math.round(r.top), bottom: Math.round(r.bottom), vh: window.innerHeight };
  }, sel);
  // Emulate a 336px keyboard: visual viewport height shrinks and the browser
  // scrolls the focused field into it.
  await page.evaluate(() => {
    const root = document.documentElement;
    root.style.setProperty("--mf-keyboard", "336px");
    document.body.style.paddingBottom = "336px";
    window.scrollBy(0, 0);
  });
  await page.waitForTimeout(300);
  const after = await page.evaluate((s) => {
    const el = document.querySelector(s);
    const r = el.getBoundingClientRect();
    const kh = parseInt(getComputedStyle(document.documentElement).getPropertyValue("--mf-keyboard") || "0", 10) || 336;
    return {
      top: Math.round(r.top),
      bottom: Math.round(r.bottom),
      coveredPx: Math.max(0, Math.round(r.bottom - (window.innerHeight - kh))),
      vh: window.innerHeight,
      keyboard: kh,
    };
  }, sel);
  await shot(`01J-keyboard-${label}`);
  await page.evaluate(() => {
    document.documentElement.style.removeProperty("--mf-keyboard");
    document.body.style.paddingBottom = "";
  });
  record(`probe-keyboard-${label}`, `${label} with keyboard: ${JSON.stringify({ before, after })}`, { before, after });
  return after;
};
await keyboard("#contact-name", "name");
await keyboard("#contact-email", "email");
await keyboard("#contact-message", "message");

// Font size of the inputs: iOS zooms a field whose font-size is under 16px.
const inputFonts = await page.evaluate(() =>
  ["#contact-name", "#contact-email", "#contact-message"].map((s) => {
    const el = document.querySelector(s);
    return el ? { id: s, font: getComputedStyle(el).fontSize, h: Math.round(el.getBoundingClientRect().height) } : null;
  })
);
record("probe-input-fonts", `contact field font sizes ${JSON.stringify(inputFonts)}`, inputFonts);

// ------------------------------------------------- 7. sticky header behaviour
await page.goto(`${BASE}/docs/0.1.0/reference`, { waitUntil: "networkidle" });
await page.waitForTimeout(400);
await page.evaluate(() => window.scrollTo(0, 1200));
await page.waitForTimeout(400);
await shot("01K-doc-scrolled");
const sticky = await page.evaluate(() => {
  const h = document.querySelector("header");
  const r = h.getBoundingClientRect();
  const first = document.querySelector("main h2, main h1");
  return {
    headerH: Math.round(r.height),
    headerTop: Math.round(r.top),
    firstHeadingTop: first ? Math.round(first.getBoundingClientRect().top) : null,
    vh: window.innerHeight,
  };
});
record("probe-sticky-header", `sticky header after 1200px scroll ${JSON.stringify(sticky)}`, sticky);

// Anchors in a doc: does a #hash land under the sticky header?
await page.goto(`${BASE}/docs/0.1.0/guides/scopes#resolution-scopes`, { waitUntil: "networkidle" });
await page.waitForTimeout(700);
await shot("01L-anchor-landing");
const anchor = await page.evaluate(() => {
  const target = [...document.querySelectorAll("h2,h3")].find((h) => h.id === "resolution-scopes");
  const h = document.querySelector("header");
  return {
    found: !!target,
    targetTop: target ? Math.round(target.getBoundingClientRect().top) : null,
    headerH: h ? Math.round(h.getBoundingClientRect().height) : null,
  };
});
record("probe-anchor-scroll", `anchor landing ${JSON.stringify(anchor)}`, anchor);

// ------------------------------------------- 8. table + code block scrolling
await page.goto(`${BASE}/docs/0.1.0/reference`, { waitUntil: "networkidle" });
await page.waitForTimeout(400);
const tabPrev = await page.evaluate(() => {
  const wrap = document.querySelector("table")?.parentElement;
  if (!wrap) return null;
  const cs = getComputedStyle(wrap);
  return {
    wrapW: Math.round(wrap.clientWidth),
    tableW: Math.round(wrap.scrollWidth),
    overflowX: cs.overflowX,
    scrollable: wrap.scrollWidth > wrap.clientWidth,
    hint: /scroll|swipe/i.test(document.body.innerText) ? "mentions" : "none",
  };
});
record("probe-table-overflow", `reference table ${JSON.stringify(tabPrev)}`, tabPrev);

// ------------------------------------------------- 9. 320px worst case
const small = await browser.newContext({ ...devices["iPhone SE"], viewport: { width: 320, height: 568 }, isMobile: true, hasTouch: true });
const sp = await small.newPage();
await sp.goto(`${BASE}/`, { waitUntil: "networkidle" });
await sp.waitForTimeout(400);
await sp.screenshot({ path: join(OUT, "01M-home-320.png") });
const hero320 = await sp.evaluate(() => {
  const btns = [...document.querySelectorAll("main section:first-of-type a")];
  return btns.map((b) => {
    const r = b.getBoundingClientRect();
    return { text: b.textContent?.trim().slice(0, 20), w: Math.round(r.width), h: Math.round(r.height) };
  });
});
record("probe-hero-320", `hero CTAs at 320px ${JSON.stringify(hero320)}`, hero320);

// The three hero CTAs wrap onto separate rows: measure vertical space used.
await small.close();

// -------------------------------------- 10. footer link targets on mobile
await page.goto(`${BASE}/`, { waitUntil: "networkidle" });
await page.waitForTimeout(300);
const footer = await page.evaluate(() => {
  const links = [...document.querySelectorAll("footer a")];
  return links.map((a) => {
    const r = a.getBoundingClientRect();
    return { text: a.textContent?.trim().slice(0, 24), w: Math.round(r.width), h: Math.round(r.height) };
  });
});
record("probe-footer-links", `footer targets ${JSON.stringify(footer)}`, footer);

await browser.close();
writeFileSync(join(OUT, "..", "probe-log.json"), JSON.stringify({ findings, consoleErrors }, null, 1));
if (consoleErrors.length) console.log("console errors:", consoleErrors.slice(0, 8));
console.log(`\n${findings.length} probes recorded to ${OUT}`);
