<!-- mf:status=DONE -->
# Workflow inventory

The application supports a small number of genuine user workflows. Each is
listed with its steps, the viewports it has to work at, and what the baseline
showed when it was driven with real touch input.

## How these were driven

`artifacts/mobile-friendly/interact.mjs` uses Playwright's `tap()` (not
`click()`), `hasTouch: true`, an `iPhone 12` device descriptor, and real
keyboard input for the search field. 20 probes were recorded in
`probe-log.json` with 15 screenshots in `screenshots/`.

## W1 — Find and read a documentation page (primary workflow)

The reason the site exists. Six steps.

| Step | Action | Baseline result |
|---|---|---|
| 1 | Land on `/` | OK, no overflow at any viewport |
| 2 | Reach the docs | OK — "Docs" in the drawer, or the home CTA |
| 3 | Open the docs tree | OK — "Browse documentation" (343×32) opens the drawer; 17 links listed |
| 4 | Scroll the tree | OK — client 756 / scroll 826, scrolls |
| 5 | Pick a page | OK — navigates, drawer closes on `pathname` change |
| 6 | Read the page | OK — wraps, no overflow, nested slugs work |

**Verdict:** the workflow completes at every viewport. Its cost is in step 3:
the docs drawer's width is content-driven because `w-80 max-w-[90vw]` did not
compile, and the trigger button is 32px tall.

## W2 — Search the documentation

| Step | Action | Baseline result |
|---|---|---|
| 1 | Tap the search control | OK — dialog opens |
| 2 | **See the input** | **FAIL — input is at `top: -74`, off-screen** |
| 3 | Type a query | OK — 11 results for `"scop"` |
| 4 | **See the results** | **FAIL in empty state — dialog is 962px in an 812px viewport** |
| 5 | Pick a result | OK once a query is typed |
| 6 | Read | OK |

**Verdict:** the workflow is *blocked at entry*. A user who taps search sees a
dialog whose input and results are both off-screen. It becomes usable only
after a blind keystroke, and a touch user cannot type without first finding a
field they cannot see. Measured geometry:

```
dialog: x16 y-75 w343 h962  (viewport height 812)
input : x53 y-74.5 w293 h48   ← off-screen
list  : y-26 h912  maxHeight: none
```

This is the worst defect in the run and it is the most-used secondary
workflow on the site.

## W3 — Use the primary navigation

| Step | Action | Baseline result |
|---|---|---|
| 1 | Tap hamburger | OK — opens |
| 2 | Read the four links | **Degraded — drawer is 136px wide, links 103×24** |
| 3 | Tap a link | OK — navigates |

**Verdict:** completes, but the drawer is less than half its declared width and
every link is 24px tall, so mis-taps are likely. The hamburger itself is
36×36.

## W4 — Copy a code sample

| Step | Action | Baseline result |
|---|---|---|
| 1 | Find a code block | OK |
| 2 | Tap the copy control | OK — copies |
| 3 | Or open the copy menu | OK — menu at `left: 0`, 175px wide, items 32px |

**Verdict:** completes. The inline copy control is **28×28** (`size-8` absent)
— the smallest target on the site.

## W5 — Switch documentation version

| Step | Action | Baseline result |
|---|---|---|
| 1 | Tap the version control | OK — menu 264×136 at `left: 70`, inside the viewport |
| 2 | Read versions | OK — items 28px tall |
| 3 | Pick one | OK |

**Verdict:** completes; items are small. Menu does not overflow.

## W6 — Change theme

| Step | Action | Baseline result |
|---|---|---|
| 1 | Tap theme toggle | 36×36, opens |
| 2 | Choose light/dark/system | OK |
| 3 | Verify persistence | OK (`next-themes`) |

**Verdict:** completes; target small.

## W7 — Send a contact message

| Step | Action | Baseline result |
|---|---|---|
| 1 | Reach `/contact` | OK |
| 2 | Fill name, email, message | OK — 16px font, so iOS does not zoom |
| 3 | Submit | OK — button reachable |

**Measured with a simulated keyboard** (`keyboard.mjs`): at a 476px visual
viewport the document is 730px, giving 254px of scroll; scrolling to the bottom
puts the submit button at 217–253, fully in view. The keyboard covers the form
but the form scrolls. **No defect.** An earlier probe that reported
`submitVisible: false` was measuring at `scrollY: 0` without attempting to
scroll, and that reading is retracted in `baseline-test-results.md`.

## W8 — Validate form errors

| Step | Action | Baseline result |
|---|---|---|
| 1 | Submit empty/invalid | OK |
| 2 | Read field errors | OK — rendered adjacent to fields |

Not driven to completion in this phase; recorded as in-scope for Phase 9
verification.

## W9 — Try the MCP playground

| Step | Action | Baseline result |
|---|---|---|
| 1 | Scroll to the playground | OK |
| 2 | Tap a preset | OK |
| 3 | Read the JSON response | OK — response scrolls inside its own box, page does not widen |

**Verdict:** completes at every viewport including 320px. This is the workflow
most likely to widen a page and it does not; the existing `overflow-x: clip`
plus the component's own scroll container handle it.

## W10 — Recover from a bad URL

| Step | Action | Baseline result |
|---|---|---|
| 1 | Navigate to a nonexistent route | OK — `not-found` renders |
| 2 | Find a way back | OK — header and footer present |

**Verdict:** fine; 13 sub-44px targets (fewest of any screen).

## Cross-workflow observations

1. **Three of ten workflows are degraded by one root cause.** W2 is blocked,
   W3 is degraded, W4 is degraded — all through utilities missing from the
   stylesheet because `.gitignore` hides `src/components/site/`.
2. **Every workflow completes at every viewport in the sense of "reachable".**
   No feature requires hover and none requires a gesture; there is no
   functionality gap. The defects are geometric, not functional.
3. **Touch-target sizes are the uniform second problem.** Every workflow except
   W7 and W9 involves controls below 44px.
4. **The docs reading workflows (W1, W9) are the strongest.** Long-form reading,
   nested slugs, dense tables and long JSON all behave correctly at 320px.
   Whatever is done to fix the header and drawers must not disturb them.

## Workflows deliberately not exercised

- **Successful contact submission** (W7 step 3 → sent state): would post to
  `/api/contact`, which sends mail. Recorded as out of scope for automated
  probing; the error and idle states are the ones that matter visually.
- **MCP protocol calls**: the endpoint is machine-facing; only the playground
  rendering is in scope.
- **Static-export (`PAGES_EXPORT=1`) behaviour**: shares components but has a
  different `STATIC_ONLY` code path in `contact-form.tsx`; noted as a
  regression risk in `fix-plan` rather than probed.
