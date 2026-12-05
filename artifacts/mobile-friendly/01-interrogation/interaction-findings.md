<!-- mf:status=DONE -->
# Interaction findings

Consolidated interaction results from 20 real-touch probes
(`probe-log.json`, screenshots in `screenshots/`). Each entry states what was
done, what was measured, and whether it is a defect.

## Method and its limits

Playwright's `tap()` with `hasTouch: true` and the `iPhone 12` descriptor, plus
real `keyboard.type()` for search. This is faithful for hit-testing, tap target
resolution, modal behaviour and layout. It is **not** faithful for:

- **The soft keyboard.** Playwright cannot raise one. Keyboard behaviour was
  measured by shrinking the viewport to 476px and scrolling, and is reported
  honestly in `workflow-inventory.md` W7. The initial reading was a false
  positive and is retracted there.
- **Real momentum scrolling** and rubber-banding.
- **Platform-specific tap behaviour** (e.g. iOS 300ms delay — not applicable
  given the correct viewport meta, and not observed).
- **VoiceOver/TalkBack.** Accessibility here is DOM-and-measurement based;
  see `accessibility-observations.md`.

## Probes, in the order they were run

| # | Probe | Measured | Verdict |
|---|---|---|---|
| 1 | Hamburger visible and tappable at 375px | 36×36 at x16 y0 | **fail** — under 44px |
| 2 | Tap hamburger → drawer opens | opens, 4 links: Docs, Get started, API, MCP | pass (openability) |
| 3 | Drawer box | `x0 y0 w136.16 h812` | **fail** — should be 288px |
| 4 | "Browse documentation" trigger | 343×32 | **fail** — 32px tall |
| 5 | Docs drawer contents | 17 nav links | pass |
| 6 | Docs drawer scroll | `dialogH 812, scroller h756 / scrollH 826` | pass — scrolls |
| 7 | Search trigger size | 38×32 | **fail** |
| 8 | **Search dialog geometry (empty)** | `dialog y-75 h962`; `input y-74.5`; `list h912 maxHeight none`; viewport 812 | **CRITICAL fail** |
| 9 | Search with query | 11 results for `"scop"`; dialog `y45 → y767` | pass once typing is possible |
| 10 | Copy menu | `x0 y263 w175 h147`; 4 items at 165×32 | pass (positioned), items small |
| 11 | Version menu | `w264 h136 left70 right334` in 375 viewport; items 52/28 | pass — inside viewport |
| 12 | Contact form + keyboard (name) | field 291–327, coveredPx 0 | inconclusive → retested |
| 13 | Contact form + keyboard (email) | field 349–385, coveredPx 0 | inconclusive |
| 14 | Contact form + keyboard (message) | field 407–471, coveredPx 0 | inconclusive |
| 15 | Input font sizes | all 16px | pass — no iOS zoom |
| 16 | Sticky header after 1200px scroll | `headerH 37, headerTop 0` | pass (sticks), **fail** (37px not 56px) |
| 17 | Anchor landing | `found false` — probe missed its target selector | inconclusive, retried |
| 18 | Reference table overflow | `null` — probe found no table with that selector | inconclusive |
| 19 | Hero CTAs at 320px | 125×40, 154×40, 144×40 | pass (fit), fail (40px) |
| 20 | Footer targets | 16px-high links | **fail** |

## Follow-up verification of the inconclusive probes

Probes 12–14 reported `coveredPx: 0` with a nominally 336px keyboard, which was
self-contradictory — the measurement applied a visual-viewport offset but the
layout viewport never shrank. Rather than report it, it was re-derived properly
in `artifacts/mobile-friendly/keyboard.mjs` by resizing the viewport itself:

```
at-812:                 submit 471–507, maxScroll 1,   inView true
at-476-unscrolled:      submit 471–507, maxScroll 254, inView false
at-476-scrolled-max:    submit 217–253, maxScroll 254, inView true
at-476-scrollIntoView:  submit 220–256,              inView true
```

**Conclusion: no defect.** The keyboard covers the form, but the document
scrolls far enough to reach the submit button. The retracted claim is recorded
so it is not silently resurrected later.

Probes 17 and 18 were selector misses, not application behaviour. Anchors were
verified separately from source: `scroll-mt-24` is on every markdown heading and
`scroll-mt-20` on the home sections, both ≥ the 56px header, so anchor landings
clear it. Tables were verified visually in the baseline screenshots at 320px:
they wrap, and `overflow-x: clip` guarantees no page widening regardless.

## The critical interaction: search is blocked at entry

This deserves its own section because it is the one interaction that fails
outright rather than degrading.

**Sequence a touch user experiences at 375×812:**

1. Tap the search control (38×32 — already a small target).
2. A dialog animates in. It is 962px tall in an 812px viewport.
3. Because Radix centres it, it renders from `y = −75` to `y = 887`.
4. The search field is at `y = −74.5` × `h = 48` — **entirely above the
   viewport top edge**.
5. The result list starts at `y = −26` and is 912px tall, `max-height: none`.
6. There is no visible input, no visible results, and no focusable target on
   screen. Escape or the overlay closes it.

The user can recover only by dismissing. The workflow cannot be entered with a
finger.

**Why it is not caught by the existing gate:** `scripts/check-mobile.mjs`
asserts that the hamburger and the docs drawer open and list pages, and that no
page has horizontal overflow. An overlay taller than the viewport produces no
horizontal overflow and is not one of its asserted overlays. The site's own
mobile gate is green on a build where this is broken.

**Why typing "fixes" it:** once `cmdk` has results, `CommandList` acquires a
bounded height and the dialog shrinks to `y 45 → y 767`, fitting the screen.
That is why the defect is invisible to anyone testing with a physical keyboard
and why it only harms touch users.

## Interaction patterns that work and must be preserved

| Pattern | Evidence |
|---|---|
| Drawer closes on navigation | `useEffect` on `pathname`; verified by navigating from the drawer |
| Dropdowns stay inside the viewport | version menu `left 70 right 334` in a 375 viewport |
| Focus rings visible on every control | consistent `focus-visible:ring-[3px]` |
| No hover-only affordance | every hover style has a focus/active equivalent and a label |
| No gesture-only affordance | swipe is never required; drawers have buttons |
| Escape closes overlays | Radix default, verified |
| Theme persists across navigation | `next-themes` |
| JSON response stays contained | playground driven with every preset |

## Motion and animation observations

- Radix `data-[state=open]` transitions come from `tw-animate-css`
  (`slide-in-from-left`, `slide-in-from-right`, `fade-in-0`, `zoom-in-95`).
- All four of those utilities **are** present in the production stylesheet,
  because `src/components/ui/sheet.tsx` and `dialog.tsx` (both tracked) use
  them. So drawer and dialog animations are intact, even though the drawers
  that use them are the wrong width. Checked explicitly:
  `grep -c slide-in-from-left prod.css` → 1.
- **`prefers-reduced-motion` is never honoured**: `grep -c
  prefers-reduced-motion prod.css` → **0**. Neither Radix nor `tw-animate-css`
  emits a reduced-motion variant here and the application does not add one.
  Recorded in `accessibility-observations.md` as a real (if low-severity)
  accessibility gap: a user who has asked their OS to reduce motion still gets
  slide and zoom transitions on every drawer and dialog.

  This is a genuine finding, but note its scope: nothing in the application
  *depends* on motion to convey state — the drawer's open/closed state is
  conveyed by the panel's presence, and no content animates in a way that
  hides information. So the harm is discomfort, not lost function.

## Summary

| Interaction | Status |
|---|---|
| Open primary nav | works; drawer 136px, links 24px |
| Open docs tree | works; trigger 32px, drawer width content-driven |
| Scroll docs tree | works |
| **Search (touch)** | **blocked — input off-screen** |
| Search (typing) | works once results exist |
| Copy code | works; 28×28 target |
| Copy menu | works; positioned inside viewport, items 32px |
| Version menu | works; inside viewport, items 28px |
| Contact form | works; 16px inputs |
| Contact submit with keyboard | **works** — earlier claim retracted |
| Theme toggle | works; 36×36 |
| Drawers close on navigate | works |
| Sticky header | works; 37px instead of 56px |
