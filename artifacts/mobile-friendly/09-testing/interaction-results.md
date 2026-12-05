<!-- mf:status=DONE -->
# Interaction results

Every interaction below was driven with Playwright against a production build,
using touch emulation (`hasTouch`, `isMobile`) at 390x844 unless noted. All
seven passed.

| # | Interaction | Result | Evidence |
|---|---|---|---|
| 1 | Drawer opens from the hamburger, closes on `Escape`, and closes on navigate | pass | drawer visible after tap; not visible after `Escape`; not visible after tapping a link |
| 2 | "Browse documentation" opens the docs drawer | pass | a second `nav[aria-label="Documentation"]` appears (one inline, one in the drawer) |
| 3 | Search opens on `Ctrl/⌘+K`, focuses the input, lists results, closes on `Escape` | pass | dialog visible; `document.activeElement` is the `INPUT`; typing `scop` yields 11 `[cmdk-item]` results; `Escape` closes |
| 4 | Theme toggle switches and persists | pass | `html class` `light` → `dark`, still `dark` after a reload |
| 5 | Code-block copy gives feedback | pass | label switches to the copied state |
| 6 | Contact form reports validation errors on empty submit | pass | 3 inline `*-error` messages |
| 7 | Keyboard reaches the header controls in order | pass | tab sequence: Open navigation menu → home → Search → Toggle theme → Get started → Browse the docs |

## Virtual keyboard

**Not reproduced.** The docs search input and the contact form inputs are 16px
(`text-base`), which is the threshold below which iOS Safari zooms the viewport on
focus, so the zoom-on-focus defect does not apply. The other half — what a
virtual keyboard does to the layout when it opens — was not observed on a real
device; `dvh` units and the dialog's `max-h-[calc(100dvh-2rem)]` are the
mechanism that makes it safe, verified by resizing the viewport rather than by
raising a keyboard.

Two concrete consequences are checked instead:

- The search input sits at the **top** of its dialog, so a keyboard covering the
  bottom half cannot hide it (measured: input at `y = 17` in a 320px-tall
  landscape viewport).
- The contact form scrolls its submit button into view; measured separately at a
  476px-tall viewport, the button is reachable at max scroll (`submitInView:
  true`). An earlier claim that it was unreachable was a measurement artefact
  and is retracted in the Phase 0 baseline.

## Hover-only and gesture-only affordances

No function depends on hover or on a gesture:

- The code-block copy button is `opacity-0` until `group-hover`, which on touch
  would leave it invisible. Fixed for touch with
  `pointer-coarse:opacity-100`, so it is always visible where hovering is
  impossible. It also responds to `focus-visible`, so keyboard users can reach it.
- The version switcher, search, theme toggle and both drawers are all click/tap
  targets backed by buttons with accessible names; none requires a long press,
  swipe or pin-zoom.
- The MCP playground presets and "Send request" are ordinary buttons.

## Interaction-specific touch targets

Measured on a touch device at 375px. Every interactive control in the shell is
now >= 44x44 except inline prose links (WCAG 2.5.8 exempts a target inside a
sentence; padding them would break the text flow).

| Control | Before | After |
|---|---|---|
| Hamburger | 36x36 | 44x44 |
| Search trigger | 38x32 | 44 tall |
| Theme toggle | 36x36 | 44x44 |
| Code copy | 28x28 | 44x44 |
| Version trigger | 90x26 | 44 tall |
| Version menu items | 28 tall | 44 tall |
| Drawer links | 24 tall | 44 tall |
| Sidebar links | 36 tall | 44 tall |
| Footer links | 16 tall | 44 tall, >= 44 wide |
| Form inputs | 36 tall | 44 tall |
| Header nav links | 32 tall | 44 tall |

Mouse users see no change: `pointer-coarse` is a media feature, so at 1280px with
a fine pointer the sidebar is still 32px and every control keeps its original
size. Verified by measurement, not by reading the class list.
