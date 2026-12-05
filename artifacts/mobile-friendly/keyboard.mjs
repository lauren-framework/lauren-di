#!/usr/bin/env node
/**
 * Honest check of the contact-form "keyboard covers the submit button" claim.
 *
 * Playwright cannot raise a real soft keyboard, so this does two things:
 *   1. Reports the layout at full height.
 *   2. Shrinks the *viewport* to a realistic keyboard-open height (476px) and
 *      checks whether the submit button is reachable — i.e. whether the
 *      document can scroll far enough to bring it fully into view.
 *
 * A submit button that is merely below the fold is NOT a defect; a submit
 * button that cannot be scrolled into view while the keyboard is open is.
 */
import { chromium, devices } from "/root/python_projects/lauren-all/lauren-di/website/node_modules/playwright/index.mjs";

const BASE = (process.argv[2] ?? "http://localhost:3320").replace(/\/$/, "");
const out = (id, v) => console.log(`${id}: ${JSON.stringify(v)}`);

const browser = await chromium.launch();
const ctx = await browser.newContext({
  ...devices["iPhone 12"],
  viewport: { width: 375, height: 812 },
  isMobile: true,
  hasTouch: true,
});
const page = await ctx.newPage();
await page.goto(`${BASE}/contact`, { waitUntil: "networkidle" });
await page.waitForTimeout(400);

const probe = () =>
  page.evaluate(() => {
    const submit = [...document.querySelectorAll("button")].find((b) =>
      /send/i.test(b.textContent || "")
    );
    const form = document.querySelector("form");
    const r = submit?.getBoundingClientRect();
    const fr = form?.getBoundingClientRect();
    const vh = window.innerHeight;
    const maxScroll = document.documentElement.scrollHeight - vh;
    // Scroll as far as the document allows and re-measure.
    return {
      vh,
      submit: r && { top: Math.round(r.top), bottom: Math.round(r.bottom), h: Math.round(r.height) },
      formBottom: fr && Math.round(fr.bottom),
      scrollY: Math.round(window.scrollY),
      maxScroll: Math.round(maxScroll),
      docHeight: document.documentElement.scrollHeight,
      submitInView: r ? r.bottom <= vh && r.top >= 0 : null,
    };
  });

out("at-812", await probe());

// Simulate keyboard-open visual height.
await page.setViewportSize({ width: 375, height: 476 });
await page.waitForTimeout(300);
out("at-476-unscrolled", await probe());

// Focus the message field, as a user would, and let the browser scroll.
await page.locator("#contact-message").tap();
await page.waitForTimeout(400);
out("at-476-focused-message", await probe());

// Scroll to the bottom of the document and see if submit lands in view.
await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
await page.waitForTimeout(400);
out("at-476-scrolled-max", await probe());

// Can we programmatically bring it into view the way a browser would on focus?
const reachable = await page.evaluate(() => {
  const submit = [...document.querySelectorAll("button")].find((b) => /send/i.test(b.textContent || ""));
  if (!submit) return null;
  submit.scrollIntoView({ block: "center" });
  const r = submit.getBoundingClientRect();
  return { top: Math.round(r.top), bottom: Math.round(r.bottom), vh: window.innerHeight, inView: r.top >= 0 && r.bottom <= window.innerHeight };
});
out("at-476-scrollIntoView", reachable);

await browser.close();
