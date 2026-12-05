<!-- mf:status=DONE -->
# Reproduction steps

Exact commands and actions to reproduce each finding. Assumes a production
standalone server on `:3320`.

## Setup

```bash
cd /root/python_projects/lauren-all/lauren-di/website
npm run build                       # next build + copy static into standalone
PORT=3320 node .next/standalone/server.js &
curl -s -o /dev/null -w '%{http_code}\n' http://localhost:3320/    # 200
```

The same server Netlify runs, so results match production. All harnesses below
live in `artifacts/mobile-friendly/` and need no new dependency
(`playwright` is already a dev dependency of the website app).

---

## MF-001 — `site/` hides the site shell from git

**No browser needed.**

```bash
cd /root/python_projects/lauren-all/lauren-di

# 1. The ignore rule that matches
git check-ignore -v website/src/components/site/site-header.tsx
# .gitignore:37:site/    website/src/components/site/site-header.tsx

# 2. Nothing from that directory is tracked
git ls-tree -r --name-only HEAD | grep -c 'website/src/components/site/'
# 0

# 3. But the files exist
ls website/src/components/site/ | wc -l
# 14

# 4. And the neighbouring directory is tracked normally
git ls-tree -r --name-only HEAD | grep -c 'website/src/'
# 50
```

To see the deployment consequence:

```bash
git clone . /tmp/clone-check && cd /tmp/clone-check/website
ls src/components/site/            # No such file or directory
npx tsc --noEmit                   # fails: cannot resolve @/components/site/...
```

---

## MF-002 — Utilities missing from the compiled stylesheet

```bash
cd /tmp
curl -s https://lauren-di.lauren-py.dev/_next/static/chunks/302df62twthr0.css -o prod.css
wc -c prod.css                     # 58332

# Absent (each returns 0)
for u in 'h-14' 'w-72' 'w-80' 'size-8' 'max-h-\[400px\]' 'max-w-\[85vw\]'; do
  printf '%-20s %s\n' "$u" "$(grep -c -- "$u" prod.css)"
done

# Present (each returns >= 1) — the controls that prove it is not "all utilities"
for u in 'max-w-7xl' 'w-3\\/4' 'slide-in-from-left' 'zoom-in-95'; do
  printf '%-20s %s\n' "$u" "$(grep -c -- "$u" prod.css)"
done
```

Then show the correlation — that each absent utility is used *only* in the
ignored directory:

```bash
cd /root/python_projects/lauren-all/lauren-di/website
grep -rln 'h-14'        src/    # src/components/site/site-header.tsx
grep -rln 'w-72'        src/    # src/components/site/mobile-nav.tsx
grep -rln 'max-h-\[400px\]' src/  # src/components/site/doc-search-dialog.tsx
grep -rln 'max-w-7xl'   src/    # several, incl. tracked src/app/page.tsx  (so it compiles)
```

Root cause confirmation:

```bash
grep -n '@import\|@source' src/app/globals.css
# 1:@import "tailwindcss";      <- no @source, so auto-detection (gitignore-aware) applies
# 2:@import "tw-animate-css";
```

---

## MF-003 — Header is 36px instead of 56px

```bash
cd /root/python_projects/lauren-all/lauren-di
node artifacts/mobile-friendly/geometry.mjs http://localhost:3320
```

Expected output includes:

```json
"header":     { "h": 37, "pos": "sticky" }
"headerInner": { "h": 36, "cls": "mx-auto flex h-14 max-w-7xl items-center gap-2 px-4 sm:gap-4 sm:px-6" }
```

Or by hand in a browser console on any page:

```js
document.querySelector("header > div").getBoundingClientRect().height   // 36
document.querySelector("header > div").className                        // ... h-14 ...
getComputedStyle(document.querySelector("header > div")).height         // "36px"
```

---

## MF-004 — Drawers are ~136px wide

```bash
cd /root/python_projects/lauren-all/lauren-di
node artifacts/mobile-friendly/interact.mjs http://localhost:3320
```

Look for:

```
probe-hamburger-drawer-box: drawer box {"x":0,"y":0,"width":136.15625,"height":812}
```

By hand (375×812 touch context), tap the hamburger, then:

```js
const d = document.querySelector('[role="dialog"]');
d.getBoundingClientRect().width          // 136.15625
getComputedStyle(d).width                // "136.156px"
getComputedStyle(d).maxWidth             // "none"     <- max-w-[85vw] absent
d.className                              // ... w-72 max-w-[85vw] gap-0
```

And the merge that removes the working fallback:

```bash
cd website && node -e "
const { twMerge } = require('tailwind-merge');
console.log(twMerge('inset-y-0 left-0 h-full w-3/4 border-r sm:max-w-sm',
                    'w-72 max-w-[85vw] gap-0'));
"
# → ... h-full border-r sm:max-w-sm w-72 max-w-[85vw] gap-0
#     note: w-3/4 is GONE, and w-72 never compiles
```

---

## MF-005 — Search dialog taller than the screen

This is the one to reproduce first, because it is the highest-harm finding.

```bash
cd /root/python_projects/lauren-all/lauren-di
node artifacts/mobile-friendly/interact.mjs http://localhost:3320
```

Look for:

```
probe-search-dialog-geometry:
  dialog {"x":16,"y":-75,"width":343,"height":962,"top":-75,"bottom":887}
  input  {"x":53,"y":-74.5,"width":293,"height":48,"bottom":-26.5}
  list   {"x":17,"y":-26,"width":341,"height":912}
  inputFont "14px"   viewportH 812
```

By hand, in a 375×812 touch context:

1. Navigate to any page (e.g. `/docs/0.1.0/guides/scopes`).
2. **Tap** the "Search documentation" button (`38×32`, top right).
3. Observe: the overlay appears, but **no input and no results are visible** —
   both are above the top edge of the screen.
4. Press Escape. Reopen. Type a character blind, or use a physical keyboard, and
   the dialog collapses to fit (`top 45 → bottom 767`) and becomes usable.

In the console while the empty dialog is open:

```js
const d = document.querySelector('[role="dialog"]');
const r = d.getBoundingClientRect();
[r.top, r.height, window.innerHeight]     // [-75, 962, 812]
const input = d.querySelector("input");
input.getBoundingClientRect().top         // -74.5
getComputedStyle(d.querySelector("[cmdk-list]")).maxHeight   // "none"
```

Arithmetic confirming the cause is height, not offset:
`(812 − 962) / 2 = −75`.

---

## MF-006 — Touch targets below 44×44

```bash
cd /root/python_projects/lauren-all/lauren-di
node artifacts/mobile-friendly/shoot.mjs http://localhost:3320
python3 - <<'EOF'
import json, collections
d = json.load(open('artifacts/mobile-friendly/00-reconnaissance/baseline-screenshots/probe-report.json'))
c = collections.Counter()
for k, v in d.items():
    for t in v.get('smallTargets', []):
        c[(t.get('tag'), t.get('w'), t.get('h'), (t.get('aria') or t.get('text',''))[:26])] += 1
for k, n in c.most_common(12):
    print(n, k)
EOF
```

Expected highlights include `('BUTTON', 28, 28, 'Copy code block')`,
`('A', 104, 16, 'Terms of Service')`, `('BUTTON', 36, 36, 'Open navigation menu')`.

By hand on any page:

```js
[...document.querySelectorAll("button, a")].filter(e => {
  const r = e.getBoundingClientRect();
  return r.width && (r.width < 44 || r.height < 44);
}).map(e => `${e.tagName} ${Math.round(e.getBoundingClientRect().width)}x${
  Math.round(e.getBoundingClientRect().height)} ${e.getAttribute("aria-label") || e.textContent.trim().slice(0,20)}`)
```

And the merge constraint for any fix:

```bash
cd website && node -e "
const { twMerge } = require('tailwind-merge');
console.log(twMerge('size-9', 'h-11 w-11'));   // 'size-9 h-11 w-11'  -> NOT overridden
console.log(twMerge('size-9', 'size-11'));     // 'size-11'           -> correct
"
```

---

## MF-007 — `prefers-reduced-motion` ignored

```bash
grep -c prefers-reduced-motion /tmp/prod.css          # 0
grep -rn 'motion-reduce' website/src/                 # (no output)

# The animations themselves do exist:
grep -c slide-in-from-left /tmp/prod.css              # 1
grep -c zoom-in-95 /tmp/prod.css                      # 1
```

By hand: set the OS or browser to reduce motion
(Chrome DevTools → Rendering → "Emulate CSS media feature
prefers-reduced-motion: reduce"), then open the hamburger drawer — it still
slides and fades.

---

## MF-008 — Header active state is colour-only

```bash
cd /root/python_projects/lauren-all/lauren-di/website
grep -rn 'aria-current' src/
# src/components/site/docs-sidebar.tsx:57:  aria-current={active ? "page" : undefined}
# (no hit in site-header.tsx)
```

In the browser at ≥768px on `/docs/0.1.0/getting-started`:

```js
[...document.querySelectorAll("header nav a")]
  .map(a => [a.textContent.trim(), a.getAttribute("aria-current")])
// [["Docs",null],["Get started",null],["API",null],["MCP",null]]
```

And the only distinguishing signal is a colour class:

```js
[...document.querySelectorAll("header nav a")].map(a => a.className.match(/text-\w+-?\w*/g))
```

---

## MF-009 — `npm run lint` lints build output

```bash
cd /root/python_projects/lauren-all/lauren-di/website
npm run lint 2>&1 | tail -3
# ✖ 5644 problems (322 errors, 5322 warnings)

npx eslint src scripts 2>&1 | tail -8
# ✖ 6 problems (3 errors, 3 warnings)

# Where the noise comes from
npm run lint 2>&1 | grep -o '^/[^:]*' | sed 's|/[^/]*$||' | sort | uniq -c | sort -rn | head -3
# almost all under .netlify/functions-internal/
```

---

## Withdrawn observation W-1 — the keyboard test done properly

Included because the original (wrong) probe is in the artefact set.

```bash
cd /root/python_projects/lauren-all/lauren-di
node artifacts/mobile-friendly/keyboard.mjs http://localhost:3320
```

```
at-812:                 submit 471–507, maxScroll 1,   submitInView true
at-476-unscrolled:      submit 471–507, maxScroll 254, submitInView false
at-476-focused-message: submit 471–507, maxScroll 254, submitInView false
at-476-scrolled-max:    submit 217–253, maxScroll 254, submitInView true
at-476-scrollIntoView:  submit 220–256,              inView true
```

The submit button **is** reachable by scrolling 254px. Not a defect.

---

## Quick single-command health check

To see the three P0 findings at once:

```bash
cd /root/python_projects/lauren-all/lauren-di
node artifacts/mobile-friendly/geometry.mjs http://localhost:3320 2>&1 | grep -E 'header|search|drawer'
```

Expected: `header h 36` (MF-003), a dialog taller than the viewport (MF-005),
and a drawer width around 136 (MF-004) — all three traceable to MF-002, whose
cause is MF-001.
