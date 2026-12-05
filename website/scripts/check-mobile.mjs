#!/usr/bin/env node
/**
 * Mobile-friendliness gate. Fails (exit 1) when any page overflows a phone
 * viewport, when navigation is unreachable on a phone, or when an MCP
 * playground response widens the page. Run against a running site:
 *
 *   node scripts/check-mobile.mjs [base-url]      (default http://localhost:3000)
 *
 * One-time browser install: `npx playwright install chromium`.
 *
 * What it asserts, at 320, 375 and 414 px wide:
 *   1. <meta name="viewport"> is present.
 *   2. No page has horizontal overflow (documentElement.scrollWidth <= width),
 *      and no element pokes past the right edge outside a scroll container.
 *      Pages: home, docs overview, and every doc page of the latest version.
 *   3. The header hamburger is visible and opens a navigation drawer; on a
 *      docs page the "Browse documentation" drawer opens and lists pages.
 *   4. On the home page, sending every MCP playground preset keeps the page
 *      inside the viewport (a long JSON response must scroll inside its box,
 *      not widen the layout).
 *   5. The footer pages (/info, /terms-of-service, /privacy-policy, /contact) fit the viewport too,
 *      and a very long contact message does not widen the page.
 *   6. Every doc page shows its version tag and a "Copy page" control.
 *   7. If the docs chat is installed, its panel (driven against a mocked /api/chat, so no
 *      API key or network is needed) stays inside the viewport with a long answer and question.
 *   8. The shell renders at its designed geometry: the header is the full `h-14`
 *      (56px) bar, and the navigation drawer is a real 272–288px panel rather
 *      than a content-width sliver.
 *
 * Gate 8 exists because both geometry failures happened *silently*: a
 * `.gitignore` rule hid `src/components/site/` from Tailwind's scanner, so
 * `h-14` and `w-72`/`max-w-[85vw]` were never compiled. Nothing overflowed, no
 * page failed to render, and the header simply collapsed to 36px with a 136px
 * drawer. A width assertion is the only thing that notices a missing utility.
 */
import { chromium } from "playwright";

const base = (process.argv[2] ?? "http://localhost:3000").replace(/\/$/, "");
/**
 * Portrait phone widths plus one short landscape viewport. The landscape entry
 * exists because the search dialog is centred at 50%/50%: a fixed 450px panel
 * that fits every portrait phone is taller than a 320px landscape viewport and
 * therefore opens *off-screen*, with the input above the top edge. Only a short
 * viewport can fail that way, so the gate has to include one.
 */
const VIEWPORTS = [
  { width: 320, height: 800 },
  { width: 375, height: 800 },
  { width: 414, height: 800 },
  { width: 568, height: 320, landscape: true },
];
const failures = [];
const fail = (msg) => {
  failures.push(msg);
  console.error(`FAIL ${msg}`);
};

const overflow = () => {
  const w = document.documentElement.clientWidth;
  const bad = [];
  document.querySelectorAll("body *").forEach((el) => {
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.right <= w + 1) return;
    for (let a = el.parentElement; a && a !== document.body; a = a.parentElement) {
      const o = getComputedStyle(a).overflowX;
      if (o !== "visible") return; // contained by a scroll/clip box
    }
    bad.push(`${el.tagName.toLowerCase()}.${String(el.className).slice(0, 40)} right=${Math.round(r.right)}`);
  });
  return { sw: document.documentElement.scrollWidth, w, bad: bad.slice(0, 4) };
};

async function docPaths() {
  const meta = await (await fetch(`${base}/api/docs`)).json();
  const version = meta.latest;
  const slugs = meta.sections.flatMap((s) => s.docs.map((d) => d.slug));
  return slugs.map((s) => (s === "index" ? `/docs/${version}` : `/docs/${version}/${s}`));
}

const browser = await chromium.launch();
try {
  const docs = await docPaths();
  if (docs.length === 0) {
    console.error(
      `FAIL ${base}/api/docs lists no pages: the server cannot find the docs (copy docs/ to website/repo-docs before building) or is not the full-server build`
    );
    process.exit(1);
  }
  for (const { width, height, landscape } of VIEWPORTS) {
    const ctx = await browser.newContext({
      viewport: { width, height },
      isMobile: true,
      hasTouch: true,
    });
    const page = await ctx.newPage();
    const tag = landscape ? `@${width}x${height}` : `@${width}px`;

    // Reduced motion (WCAG 2.3.3 / MF-007): with the OS setting on, the drawer
    // must arrive without travelling or scaling. Only asserted once, on the
    // first viewport — the rule is a media query, not per-breakpoint.
    if ((width === VIEWPORTS[0].width && !landscape)) {
      const rm = await browser.newContext({
        viewport: { width: 375, height: 812 },
        isMobile: true,
        hasTouch: true,
        reducedMotion: "reduce",
      });
      const rmPage = await rm.newPage();
      await rmPage.goto(base + (docs[1] ?? docs[0]), { waitUntil: "networkidle" });
      await rmPage.getByRole("button", { name: /open navigation menu/i }).click();
      await rmPage.waitForTimeout(150);
      const m = await rmPage.evaluate(() => {
        const d = document.querySelector("[role=dialog]");
        if (!d) return null;
        const cs = getComputedStyle(d);
        const secs = (v) => Math.max(0, ...v.split(",").map((x) => parseFloat(x) || 0));
        return {
          anim: secs(cs.animationDuration),
          trans: secs(cs.transitionDuration),
          transform: cs.transform,
        };
      });
      if (!m) fail("reduced motion: drawer did not open");
      else {
        if (m.transform !== "none") fail(`reduced motion: drawer has transform ${m.transform} (expected none)`);
        if (m.anim > 0.05) fail(`reduced motion: animation-duration ${m.anim}s is not neutralised`);
        if (m.trans > 0.05) fail(`reduced motion: transition-duration ${m.trans}s is not neutralised`);
      }
      await rm.close();
    }

    for (const path of ["/", "/info", "/terms-of-service", "/privacy-policy", "/contact", ...docs]) {
      await page.goto(base + path, { waitUntil: "networkidle" });
      if ((await page.locator('meta[name="viewport"]').count()) === 0) {
        fail(`${path} ${tag}: no <meta name="viewport">`);
      }
      const o = await page.evaluate(overflow);
      if (o.sw > o.w || o.bad.length) {
        fail(`${path} ${tag}: overflow scrollWidth=${o.sw} > ${o.w} ${o.bad.join("; ")}`);
      }
      if (path.startsWith("/docs/")) {
        if ((await page.getByText(/Copy page/i).count()) === 0) {
          fail(`${path} ${tag}: no "Copy page" control`);
        }
        if ((await page.getByText(/^v\d/).count()) === 0) {
          fail(`${path} ${tag}: no version tag on the page`);
        }
        // The docs use HTML comments as tooling annotations (`<!-- docs-contract:
        // run -->`). `markdown.tsx` strips them before parsing, because without
        // `rehype-raw` react-markdown treats a comment as character data and
        // renders it as visible text. Assert the rendered body, not the source.
        const leaked = await page.evaluate(() =>
          (document.querySelector("article, main")?.textContent ?? "").includes("<!--"),
        );
        if (leaked) fail(`${path} ${tag}: an HTML comment rendered as visible text`);
      }
    }

    // Navigation reachable on a phone.
    await page.goto(base + (docs[1] ?? docs[0]), { waitUntil: "networkidle" });
    const burger = page.getByRole("button", { name: /open navigation menu/i });
    if (!(await burger.isVisible())) fail(`header hamburger not visible ${tag}`);
    else {
      await burger.click();
      if (!(await page.getByRole("navigation", { name: /mobile main/i }).isVisible())) {
        fail(`hamburger did not open the nav drawer ${tag}`);
      }
      await page.keyboard.press("Escape");
    }

    // Shell geometry: a missing utility fails silently, so measure it.
    const shell = await page.evaluate(() => {
      const header = document.querySelector("header");
      const h = header ? Math.round(header.getBoundingClientRect().height) : 0;
      return { header: h };
    });
    // h-14 = 56px plus the header's 1px bottom border.
    if (shell.header < 56 || shell.header > 58) {
      fail(`header height ${shell.header}px ${tag}: expected 56-58px (h-14); is the shell compiled?`);
    }
    if ((await burger.isVisible())) {
      await burger.click();
      const drawerW = await page.evaluate(() => {
        const nav = document.querySelector('nav[aria-label="Mobile main"]');
        const panel = nav?.closest("[role=dialog]") ?? nav?.parentElement ?? null;
        return panel ? Math.round(panel.getBoundingClientRect().width) : 0;
      });
      // w-72 = 288px, clamped by max-w-[85vw] on narrow screens.
      const expected = Math.min(288, Math.round(width * 0.85));
      if (Math.abs(drawerW - expected) > 2) {
        fail(`nav drawer width ${drawerW}px ${tag}: expected ~${expected}px (w-72 / max-w-[85vw]); is the shell compiled?`);
      }
      await page.keyboard.press("Escape");
    }
    const browse = page.getByText("Browse documentation");
    if (!(await browse.isVisible())) fail(`"Browse documentation" not visible ${tag}`);
    else {
      await browse.click();
      if ((await page.getByRole("navigation", { name: /^documentation$/i }).count()) === 0) {
        fail(`docs drawer did not open ${tag}`);
      }
      await page.keyboard.press("Escape");
    }

    // Search dialog: the panel is positioned at 50%/50%, so a fixed height taller
    // than the viewport is centred off-screen and the input becomes untappable.
    await page.keyboard.press("Escape");
    await page.keyboard.press("Control+k");
    await page.waitForTimeout(600);
    const search = await page.evaluate(() => {
      const d = document.querySelector('[data-slot="dialog-content"]');
      if (!d) return null;
      const rc = d.getBoundingClientRect();
      const ir = d.querySelector("input")?.getBoundingClientRect();
      return {
        top: Math.round(rc.top),
        bottom: Math.round(rc.bottom),
        vh: window.innerHeight,
        inputTop: ir ? Math.round(ir.top) : null,
        inputBottom: ir ? Math.round(ir.bottom) : null,
      };
    });
    if (search) {
      if (search.top < 0 || search.bottom > search.vh) {
        fail(`search dialog ${tag}: ${search.top}..${search.bottom} outside viewport (vh=${search.vh})`);
      }
      if (search.inputTop === null || search.inputTop < 0 || search.inputBottom > search.vh) {
        fail(`search input ${tag}: top=${search.inputTop} not fully on screen (vh=${search.vh})`);
      }
    } else {
      fail(`search dialog did not open from Ctrl+K ${tag}`);
    }
    await page.keyboard.press("Escape");

    // MCP playground responses must not widen the page.
    await page.goto(base + "/", { waitUntil: "networkidle" });
    const presets = page.locator("#mcp button.font-mono");
    const n = await presets.count();
    for (let i = 0; i < n; i++) {
      await presets.nth(i).click();
      await page.getByText("Send request").click();
      await page.waitForTimeout(700);
      const o = await page.evaluate(overflow);
      if (o.sw > o.w) {
        fail(`MCP preset #${i} ${tag}: page widened to ${o.sw}px (> ${o.w})`);
      }
    }
    // Contact form: a long unbroken message must not widen the page, and the form must be usable.
    await page.goto(base + "/contact", { waitUntil: "networkidle" });
    const msg = page.getByLabel("Message");
    if ((await msg.count()) > 0) {
      await msg.fill("y".repeat(3000));
      const o = await page.evaluate(overflow);
      if (o.sw > o.w || o.bad.length) fail(`/contact long message ${tag}: overflow scrollWidth=${o.sw} > ${o.w}`);
      if (!(await page.getByRole("button", { name: /send message/i }).isVisible())) {
        fail(`/contact submit button not visible ${tag}`);
      }
    }

    // Docs chat (only when installed): drive the real widget against a mocked
    // /api/chat so no key or network is needed. A long unbreakable answer and a
    // long unbreakable question must not widen the page.
    const chat = await ctx.newPage();
    const long = "x".repeat(400);
    await chat.route("**/api/chat", async (route) => {
      if (route.request().method() === "GET") {
        return route.fulfill({ json: { enabled: true, model: "openrouter/free" } });
      }
      const delta = `Answer with a long token ${long} and code:\n\n\`\`\`\n${long}${long}\n\`\`\`\n`;
      return route.fulfill({
        status: 200,
        headers: {
          "content-type": "text/event-stream",
          "x-chat-sources": encodeURIComponent(JSON.stringify([{ slug: "index", title: "Overview" }])),
        },
        body: `data: ${JSON.stringify({ choices: [{ delta: { content: delta } }] })}\n\ndata: [DONE]\n\n`,
      });
    });
    await chat.goto(base + "/", { waitUntil: "networkidle" });
    const ask = chat.getByRole("button", { name: /ask the docs/i });
    // The widget probes /api/chat after hydration; give it a moment to appear.
    await ask.first().waitFor({ timeout: 4000 }).catch(() => {});
    if ((await ask.count()) === 0) {
      if (width === VIEWPORTS[0].width) console.log("chat gate: skipped (chat widget not installed)");
    } else {
      await ask.click();
      const box = chat.getByLabel("Your question");
      await box.fill(long + long);
      await chat.getByRole("button", { name: /send question/i }).click();
      await chat.getByText(/Answer with a long token/).waitFor({ timeout: 5000 }).catch(() => {
        fail(`chat answer never rendered ${tag}`);
      });
      const o = await chat.evaluate(overflow);
      if (o.sw > o.w || o.bad.length) fail(`chat panel ${tag}: overflow scrollWidth=${o.sw} > ${o.w} ${o.bad.join("; ")}`);
      if (!(await box.isVisible())) fail(`chat input not visible ${tag}`);
    }
    await chat.close();
    await ctx.close();
  }
} finally {
  await browser.close();
}

if (failures.length) {
  console.error(`\nmobile gate: ${failures.length} failure(s)`);
  process.exit(1);
}
console.log("mobile gate: OK (no overflow, nav reachable, version tag + copy control on every doc page)");
