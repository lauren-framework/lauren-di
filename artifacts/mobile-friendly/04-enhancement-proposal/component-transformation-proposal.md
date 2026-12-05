<!-- mf:status=DONE -->
# Component transformation proposal

Per-component changes. This is the most concrete document in the phase: it names
each file, what changes in it, and what must not.

## Change footprint, in files

| File | Tracked today? | Change | Enh |
|---|---|---|---|
| `.gitignore` (repo root) | yes | `site/` → `/site/` | ENH-001 |
| `website/src/components/site/` (14 files) | **no** | `git add` | ENH-001 |
| `website/src/app/globals.css` | yes | add `@source`; add reduced-motion rule | ENH-002, ENH-005 |
| `website/src/components/ui/button.tsx` | yes | touch-target treatment | ENH-004 |
| `website/src/components/site/site-header.tsx` | **no** | `aria-current` + non-colour active cue | ENH-006 |
| `website/src/components/site/mobile-nav.tsx` | **no** | link padding to 44px; fix `set-state-in-effect` | ENH-004, ENH-007 |
| `website/src/components/site/doc-search-dialog.tsx` | **no** | bound dialog by `100dvh` | ENH-003 |
| `website/src/components/site/doc-copy-button.tsx` | **no** | `size-11`, menu item padding | ENH-004 |
| `website/src/components/site/site-footer.tsx` | **no** | link padding; remove unused disable | ENH-004, ENH-007 |
| `website/src/components/site/docs-sidebar.tsx` | **no** | link padding | ENH-004 |
| `website/src/components/site/version-switcher.tsx` | **no** | item padding | ENH-004 |
| `website/src/hooks/use-mobile.ts` | yes | fix or delete (no importers) | ENH-007 |
| `website/scripts/check-mobile.mjs` | yes | assert header height + drawer width | ENH-002 |
| `website/eslint.config.*` / `package.json` | yes | ignore build output | ENH-007 |

Note that six of the files to be edited are **currently untracked** — which is
why ENH-001 must be first. Editing them before tracking would produce no diff.

## Component-by-component

### `ui/button.tsx` — the size scale

**Serves:** MF-006 · **Finding constraint:** `tailwind-merge` will not let
`h-11 w-11` override `size-9`.

Today:
```ts
default: "h-9 px-4 py-2 has-[>svg]:px-3",
sm:      "h-8 gap-1.5 rounded-md px-3 has-[>svg]:px-2.5",
lg:      "h-10 rounded-md px-6 has-[>svg]:px-4",
icon:    "size-9",
```

Proposal: keep the visual sizes, add a minimum *hit area* that only applies to
coarse pointers or narrow viewports. Two viable shapes:

- **Preferred:** a min-height/min-width on the existing sizes plus matching
  negative-margin-free padding, guarded by a coarse-pointer variant, so desktop
  pixel measurements are provably unchanged.
- **Simpler fallback:** raise `sm`→40px, `default`→44px, `icon`→`size-11`
  outright. Changes desktop geometry, so it needs the full desktop sweep and is
  second choice.

The preferred shape is chosen because the desktop layout is correct today and the
regression contract forbids changing it. It must be verified that the chosen
variant actually compiles — write the class, build, grep the stylesheet. Given
this run's root cause, assuming a class compiles is exactly the mistake to avoid.

**Must not change:** the visual size of buttons on fine-pointer devices; focus
ring; disabled behaviour; the `[&_svg]` rules.

### `site-header.tsx`

**Serves:** MF-003 (via ENH-002), MF-008

Changes:
1. Nothing needed for the height — `h-14` is already in the markup and will
   compile once the directory is tracked. Verify, do not edit.
2. Add `aria-current={active ? "page" : undefined}` to each nav link.
3. Add a non-colour cue for the active link (border or weight), so the state is
   not conveyed by `text-foreground`/`text-muted-foreground` alone.
4. Keep `size="icon"` on the hamburger/theme; the touch treatment comes from
   `button.tsx`.
5. Remove the unused `eslint-disable` directive reported at baseline.

**Must not change:** `sticky top-0 z-40`, `max-w-7xl` cap, `md:flex` nav
visibility, `ml-auto` control group, `supports-[backdrop-filter]` behaviour.

### `mobile-nav.tsx`

**Serves:** MF-004 (via ENH-002), MF-006, MF-007

Changes:
1. Widths (`w-72 max-w-[85vw]`, `w-80 max-w-[90vw]`) already declared — they
   compile once tracked. Verify.
2. Link rows: `py-2.5` → `py-3` (or equivalent) so each is ≥ 44px, in both
   drawers.
3. Replace `useEffect(() => setOpen(false), [pathname])` with a
   derive-don't-store pattern, or keep it and resolve the lint rule honestly. Do
   not add a suppression.

**Must not change:** the two-drawer split, `side="left"`, the close-on-navigate
*behaviour* (only its implementation), the `sr-only` `SheetDescription`, the
`aria-label="Open navigation menu"`.

### `doc-search-dialog.tsx`

**Serves:** MF-005

Changes:
1. `CommandList` keeps `max-h-[400px]` — it compiles once tracked.
2. Add `max-h-[calc(100dvh-2rem)]` (or equivalent) to the dialog/content so
   containment is structural, not dependent on the list's own cap.
3. Ensure the input is visible and focused immediately on open in the empty
   state.

**Must not change:** the `cmdk` result behaviour, keyboard shortcut handling,
result rendering, the dialog's labelling.

**Verification is mandatory at five touch widths** (320/375/430/768/1024) because
this is the highest-harm finding.

### `doc-copy-button.tsx`

**Serves:** MF-006

Changes: `size-8` on the inline control will compile once tracked → 32px. Still
below 44, so raise to `size-11`; menu items get `py-3`.

**Must not change:** the four menu actions and their order, the clipboard
behaviour, the `aria-label`.

### `site-footer.tsx`

**Serves:** MF-006, MF-007

Changes: link padding to a 44px row; remove the unused `eslint-disable`.

**Must not change:** the link set, the ordering, the `<footer>` landmark.

### `docs-sidebar.tsx`

**Serves:** MF-006

Changes: link rows 36px → ≥ 44px.

**Must not change:** `aria-current` (already correct at line 57), the
`hidden lg:block` / mobile variant split, the section grouping.

### `version-switcher.tsx`

**Serves:** MF-006

Changes: menu items 28px → ≥ 44px; `size-3.5` icons will finally render at their
declared size once tracked.

**Must not change:** the version list, the routing behaviour, the badge logic.

### `use-mobile.ts`

**Serves:** MF-007

No importers. Two honest options: delete it, or fix the effect. Deleting removes
dead code and one of the three lint errors; keeping it implies intent to use it,
which would reintroduce JavaScript viewport detection — which this run has
rejected on the grounds that CSS-only branching is why orientation reflow works.
**Recommended: delete.** Decide with evidence (a fresh `grep` for importers) at
implementation time, not by assumption.

### `scripts/check-mobile.mjs`

**Serves:** MF-002 (prevention)

Add two assertions to the project's existing mobile gate:
- header height ≥ 48px (so a 36px header fails the gate)
- drawer width ≥ 70% of viewport at phone widths

This is the change that prevents recurrence: the gate was green on a broken
build because it only asserted overflow and openability.

**Must not weaken** any existing assertion.

## What is explicitly unchanged

| Component | Why untouched |
|---|---|
| `components/markdown.tsx` | Reading typography and code/table containment are correct; measured at every viewport |
| `mcp-playground.tsx` | JSON containment correct at 320px |
| `contact-form.tsx` | 16px inputs, scrolls correctly; only inherits the button treatment |
| `doc-toc.tsx` | Correctly hidden below `xl`; showing it earlier would squeeze prose |
| `doc-pager.tsx` | Stacks correctly below `sm` |
| `version-badge.tsx` | Correctly hidden below `sm` |
| `legal-page.tsx` | Prose shell fine; content status is an owner decision |
| All 13 `ui/*` except `button.tsx` | Sizes are driven by `button.tsx`; changing them individually would fragment the system |
| `lib/docs-versions.ts`, `site.config.ts` | Not layout; `legalReviewed: false` is an owner decision |

## Sequencing within the component work

1. ENH-001 — track the files (no functional change; enables diffs).
2. Build and **diff all 80 screenshots**. This isolates the collateral effect of
   restoring compilation before any deliberate edit, so if something unexpected
   moves, it is attributable to the restore and not to a later change.
3. ENH-002's guard (`@source`, gate assertions).
4. ENH-003 (search overlay) — verify at five touch widths.
5. ENH-004 (touch targets) — verify desktop unchanged.
6. ENH-005, ENH-006, ENH-007.

Step 2 is the non-obvious one and the most valuable: it separates "what the
restore changed" from "what our edits changed".
