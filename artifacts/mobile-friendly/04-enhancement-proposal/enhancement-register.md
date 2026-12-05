<!-- mf:status=DONE -->
# Enhancement register

Each enhancement traces to the finding(s) that justify it. Scope is deliberately
conservative: this run restores declared design and fixes defects. It does not
redesign the site.

Legend for **Effort**: S (< 1 h) · M (1–4 h) · L (half a day+).

| ID | Enhancement | Findings | Gap | Classification | Effort | Priority |
|---|---|---|---|---|---|---|
| ENH-001 | Scope the `site/` ignore rule and track the site shell | MF-001 | GAP-001 | Critical | S | 1 |
| ENH-002 | Make Tailwind see the shell (verify compile + `@source` guard) | MF-002, MF-003, MF-004 | GAP-002 | Critical | S | 2 |
| ENH-003 | Make the search overlay fit the viewport | MF-005 | GAP-003 | Critical | S | 3 |
| ENH-004 | Raise interactive controls to 44 × 44 on touch | MF-006 | GAP-004 | High | M | 4 |
| ENH-005 | Honour `prefers-reduced-motion` | MF-007 | GAP-005 | Medium | S | 5 |
| ENH-006 | Expose the active section in the header nav | MF-008 | GAP-006 | Medium | S | 6 |
| ENH-007 | Make the lint command a usable gate | MF-009 | GAP-007 | Medium | S | 7 |

No finding is deferred: all nine are addressed, because all seven enhancements
are small enough to land in one run and the Critical ones are interdependent.

## Detail

### ENH-001 — Scope the `site/` ignore rule and track the site shell

**Findings:** MF-001 · **Gap:** GAP-001 · **Classification:** Critical · **Effort:** S

Change the root `.gitignore` pattern from `site/` to an anchored
`/site/` so it matches only the mkdocs output at the repository root, then
`git add website/src/components/site/`.

Also add a one-line comment naming why the anchor matters, so the next person to
edit that file does not remove it.

**Verification:** `git check-ignore website/src/components/site/` exits non-zero;
`git ls-tree -r HEAD | grep -c components/site/` → 14;
`git status` shows no ignored source files under `website/src`.

**Risk:** none to the application. The only thing that could break is the mkdocs
contract — `/site/` still ignores `site/index.html`, which
`tests/unit/test_gitignore_contract.py` asserts.

---

### ENH-002 — Make Tailwind see the shell

**Findings:** MF-002, MF-003, MF-004 · **Gap:** GAP-002 · **Classification:** Critical · **Effort:** S

ENH-001 fixes the cause as a side effect, because the scanner will then include
the directory. This enhancement is the *proof plus the guard*:

1. Confirm the utilities now compile (`h-14`, `w-72`, `w-80`, `size-8`,
   `max-h-[400px]`, `max-w-[85vw]`, `max-w-[90vw]`, `w-64`, `size-3.5`).
2. Add an explicit `@source` declaration in `globals.css` so the stylesheet does
   not depend on `.gitignore` semantics at all — defence in depth, so this class
   of defect cannot recur if the ignore rules change again.
3. Add a regression check to the project's existing mobile gate
   (`website/scripts/check-mobile.mjs`) asserting the header is ≥ 48px and the
   drawer is ≥ 70 % of the viewport width. This is the assertion whose absence
   let the defect ship.

**Verification:** the nine utilities are present in a freshly built stylesheet;
`geometry.mjs` reports header `h === 56`, drawer width in 272–288 at 375px.

**Risk:** low. The `@source` path must be relative to `globals.css`
(`../../components/site` if declared in `src/app/`) — a wrong path silently
reintroduces the defect, which is why verification is the built stylesheet, not
the file contents.

Deliberately **not** changed: no `tailwind.config.js` is introduced. Tailwind 4
is configured in CSS here and that stays.

---

### ENH-003 — Make the search overlay fit the viewport

**Findings:** MF-005 · **Gap:** GAP-003 · **Classification:** Critical · **Effort:** S

Mostly resolved by ENH-002 restoring `max-h-[400px]`. The remaining work is to
make containment **structural** rather than dependent on one utility, so the
overlay cannot exceed the viewport even if the list content is unbounded:

- Bound the dialog itself with a `max-h-[calc(100dvh-2rem)]` (dynamic viewport
  height, so a browser chrome collapse does not re-introduce the overflow) and
  let the list scroll inside it.
- Keep `max-h-[400px]` as the comfortable desktop height.

**Verification:** `interact.mjs` `probe-search-dialog-geometry` shows
`input.top ≥ 0`, `dialog.height ≤ viewportHeight`, and the input visible in the
empty state at 320/375/430/768/1024. Screenshot before/after.

**Risk:** low, but this overlay is the highest-harm finding, so it gets its own
before/after screenshots and must be re-verified at all five touch widths.

---

### ENH-004 — Raise interactive controls to 44 × 44 on touch

**Findings:** MF-006 · **Gap:** GAP-004 · **Classification:** High · **Effort:** M

Extend the existing design system rather than overriding call sites:

- Add a touch-target treatment in `src/components/ui/button.tsx` so every size
  has a ≥ 44px hit area at touch widths while keeping its visual size on desktop.
  The cleanest option is a `min-h-11` (and `size-11` for `icon`) applied through
  a `pointer-coarse:` / width-based variant, so desktop geometry is untouched.
- Fix the genuinely small non-button controls at their call sites:
  `site-footer` links (16px → `py-3` padding, giving a 44px row),
  `mobile-nav` drawer links (24px → `py-3`),
  `version-switcher` items (28px),
  `doc-copy-button` (28×28 → `size-11` and menu items `py-3`),
  `docs-sidebar` links (36px → `py-2.5`).

**Constraint to respect (measured):** `tailwind-merge` does not let `h-11 w-11`
override `size-9`; use `size-11`. Verified in Phase 1.

**Verification:** `shoot.mjs` `smallTargets` count per route drops to only
intentional exceptions (inline prose links); the copy control measures ≥ 44;
desktop probes at 1280/1440/1920 show layout unchanged except the header height
from ENH-002.

**Risk:** medium — widest blast radius of any enhancement. Requires the full
desktop regression sweep because it touches the shared primitive.

---

### ENH-005 — Honour `prefers-reduced-motion`

**Findings:** MF-007 · **Gap:** GAP-005 · **Classification:** Medium · **Effort:** S

Add a reduced-motion rule that neutralises the sheet/dialog entrance and exit
animations, keeping opacity changes only. Either a `motion-reduce:` variant on
the existing classes or one media query in `globals.css`.

**Verification:** `grep -c prefers-reduced-motion` on the built stylesheet ≥ 1;
with DevTools emulating the feature, the drawer appears without slide or zoom.

**Risk:** none to layout — motion only.

---

### ENH-006 — Expose the active section in the header nav

**Findings:** MF-008 · **Gap:** GAP-006 · **Classification:** Medium · **Effort:** S

Add `aria-current={active ? "page" : undefined}` to the header nav links, using
the pattern already correct at `docs-sidebar.tsx:57`, and add a non-colour visual
cue (a bottom border or a weight change) so the state is not colour-only.

**Verification:** rendered DOM shows `aria-current="page"` on the active link at
≥768px; the active state remains distinguishable with colour removed
(screenshot in grayscale).

**Risk:** none. Editing `site-header.tsx` — sequenced after ENH-002 to avoid
conflicting with its changes to the same class strings.

---

### ENH-007 — Make the lint command a usable gate

**Findings:** MF-009 · **Gap:** GAP-007 · **Classification:** Medium · **Effort:** S

Add `.next/`, `.netlify/`, `node_modules/`, `repo-docs/` and `out/` to the ESLint
ignores so `npm run lint` reflects source only. Then address the 3 real source
errors (`react-hooks/set-state-in-effect` in `use-mobile.ts` and
`mobile-nav.tsx`) and remove the 2 unused `eslint-disable` directives.

For the effect-setState errors the correct fix is not a suppression: the drawer
close-on-navigate can be derived rather than stored, and `use-mobile.ts` has no
importers at all, so the honest options are to fix or delete it. Decided in the
implementation phase, not pre-committed here.

**Verification:** `npm run lint` exits 0 with a count compatible with
`npx eslint src scripts`.

**Risk:** low, but deleting `use-mobile.ts` needs a check that nothing imports it
(verified: nothing does).

---

## What is explicitly out of scope

| Not proposed | Why |
|---|---|
| Redesigning the drawer, header or search UI | They are designed correctly; the declarations are inert. Restoring them is the fix. |
| Changing breakpoints | The `md`/`lg`/`xl` handovers are correct; the 768px touch problem is solved by raising control sizes, not by moving a breakpoint. |
| Introducing JavaScript viewport detection | CSS-only branching is why orientation reflow has no stale state. `useIsMobile` is unused and should stay unused or be deleted. |
| Adding a type scale or spacing tokens | Would restyle the desktop site; the existing ad-hoc utilities are the project's convention. |
| Adding a component test framework | Valuable follow-up, but a new dependency and a separate decision — not smuggled into this run. |
| Touching legal page content | `legalReviewed: false` is an owner decision. |
| Changing machine surfaces (`/api/*`, `/llms.txt`) | Out of the responsive scope; must merely not regress. |
| Full WCAG audit | Belongs to `accessibility-audit`; this run's accessibility work is limited to what the mobile evidence establishes. |
