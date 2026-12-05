<!-- mf:status=DONE -->
# Navigation architecture

How the user moves through the application after this run, and why the structure
is unchanged while the rendering is.

## Structural decision: three navigation modes, unchanged

| Width | Primary nav | Docs tree | Version | In-page TOC |
|---|---|---|---|---|
| < 640px | hamburger → drawer | "Browse documentation" → drawer | dropdown | hidden |
| 640–767px | hamburger → drawer | "Browse documentation" → drawer | badge visible (`sm`) | hidden |
| 768–1023px | horizontal links | "Browse documentation" → drawer | dropdown | hidden |
| 1024–1279px | horizontal links | sticky sidebar | dropdown | hidden |
| ≥ 1280px | horizontal links | sticky sidebar | dropdown | sticky TOC |

The structure is measured correct at every handover, in both directions. **This
run does not change it.** It changes the geometry of the elements within it.

## Why the split exists (and is right)

- **Primary nav is global** — Docs, Get started, API, MCP. Four destinations that
  apply everywhere.
- **Docs tree is contextual** — 17+ pages that only make sense inside `/docs`.
  Putting them in the global drawer would bury four global links under a
  seventeen-item tree.
- **Search is the escape hatch** — on a phone there is no visible tree, so search
  is the fast path. This is why its being unusable is the highest-harm finding:
  it is not a convenience layered over a visible structure, it *is* the structure
  for that device class.

That last point is the architectural reason MF-005 outranks MF-004. A 136px
drawer is ugly but functional; a broken search removes the only fast route into a
30-page tree.

## Layer model

```
┌─ Layer 3: contextual overlays ────────────────────────┐
│  docs drawer · TOC (inline, not overlay at xl)        │
├─ Layer 2: global overlays ────────────────────────────┤
│  search dialog · version dropdown · copy dropdown ·   │
│  theme menu                                           │
├─ Layer 1: primary navigation ─────────────────────────┤
│  header: wordmark · nav links / hamburger · controls  │
├─ Layer 0: document ───────────────────────────────────┤
│  content · sidebar (lg) · pager                       │
└───────────────────────────────────────────────────────┘
```

Rules:
- Only one Layer-2/3 overlay is open at a time (Radix manages this per overlay;
  they do not stack in practice because each closes on outside interaction).
- The header (Layer 1) stays visible above the document (Layer 0) via
  `sticky top-0 z-40`.
- Overlays (Layer 2/3) render in portals above everything (`z-50`).

## Per-mode specification

### Mode A — hamburger (below 768px)

| Property | Before | After |
|---|---|---|
| Trigger size | 36 × 36 | ≥ 44 × 44 hit area |
| Trigger label | `aria-label="Open navigation menu"` | unchanged |
| Drawer width | 136.16px (broken) | 288px at 375px, 272px at 320px |
| Drawer links | 24px tall | ≥ 44px tall |
| Close on navigate | yes | yes (unchanged behaviour) |
| Backdrop / Escape | yes (Radix) | unchanged |

### Mode B — horizontal nav (768px and above)

| Property | Before | After |
|---|---|---|
| Link size | 32px tall | ≥ 44px hit area at coarse pointers |
| Active state | colour only, no `aria-current` | `aria-current="page"` + non-colour cue |
| Control spacing | `gap-2` (8px) | ≥ 12px per Apple HIG |
| Overflow | none measured | none |

### Mode C — docs sidebar (1024px and above)

| Property | Before | After |
|---|---|---|
| Sidebar links | 36px tall | ≥ 44px |
| `aria-current` | correct at `docs-sidebar.tsx:57` | unchanged |
| Sticky offset | `top-14` under a 36px header (20px gap) | flush under a 56px header |

## Search: the one behavioural addition

Search is architecturally the same (a Radix `CommandDialog` with `cmdk`), but it
gains containment it did not have:

| Property | Before | After |
|---|---|---|
| Dialog height | 962px in 812px viewport | ≤ viewport |
| Input on open | `top: −74.5` (off-screen) | visible, focused |
| Result list | unbounded, 912px | scrolls inside the dialog, capped |
| Containment | none | `max-h-[400px]` + `dvh` cap |

Behaviour (focus trap, Escape, backdrop, result selection) is untouched — Radix
provides it correctly today (R8).

## State model

| State | Owner | Persistence |
|---|---|---|
| Drawer open/closed | local `useState` | closes on navigation |
| Search open | `CommandDialog` | closes on select/Escape |
| Theme | `next-themes` | localStorage |
| Active route | `usePathname()` | derived from URL, never stored |
| Active link styling | derived from `usePathname()` | derived |
| `aria-current` | **derived** from `usePathname()` | no new state |

The `aria-current` addition introduces **no new state** — it is derived from the
same `pathname` value the active styling already uses. That keeps the change
minimal and avoids a second source of truth.

## Accessibility contract for navigation

| Requirement | Status |
|---|---|
| Every nav control reachable by keyboard | passes today; must hold |
| Every icon-only control labelled | passes today; must hold |
| Landmarks: `<header>`, `<nav aria-label>`, `<footer>` | passes today; must hold |
| Focus trapped in modals | Radix, passes |
| Focus restored on close | Radix, passes |
| Active destination exposed | **fails today** (MF-008) → fixed |
| No hover-only affordance | passes today; must hold |
| No gesture-only affordance | passes today; must hold |
| Targets ≥ 44 × 44 at touch widths | **fails today** (MF-006) → improved |
| Motion respects preference | **fails today** (MF-007) → fixed |

## Rejected architectural changes

| Change | Rejected because |
|---|---|
| Merge the two drawers into one | Burdens the global menu with 17 contextual links |
| Move the `md` breakpoint to ~900px so tablets get the drawer | Regresses 768px laptops; the real fix is control size |
| Add a bottom navigation bar on phones | Introduces a second navigation surface and a new safe-area concern; the header + drawer already cover the four destinations |
| Make the docs tree a `<select>` on phones | Loses hierarchy and `aria-current`; a 17-item select is worse than a scrollable list |
| Show the TOC as a phone overlay | A third overlay on a surface whose reading experience is already the strongest |
| Add swipe-to-open | No feature may depend on a gesture; the button exists and is labelled |
| Persist drawer state across navigation | Contradicts the close-on-navigate behaviour that is measured correct |

## What a user experiences

**Phone.** Tap hamburger → a 288px drawer with four 44px rows. Tap "Docs" → the
drawer closes, the docs page loads. Tap "Browse documentation" → a 320px drawer
with the page tree, 44px rows, scrolling to reach the last of 17 links. Or tap
search → an overlay that fits the screen with a visible, focused input, type, and
pick a result.

**Tablet.** Horizontal nav with 44px targets, no hamburger. Docs tree still
behind "Browse documentation" until 1024px, then a sidebar.

**Desktop.** Exactly today's layout, with a 56px header instead of 36px, and the
current section visible in the nav both visually and to assistive technology.
