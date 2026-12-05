<!-- mf:status=DONE -->
# Layout proposal

How layout should behave after this work. The emphasis is on what is *not*
changing, because layout is the area where the application is already correct and
where unrequested tinkering would do the most damage.

## The layout inventory, and what happens to each

| Surface | Today | Change |
|---|---|---|
| Header bar height | 36px (should be 56px) | **restored** to 56px |
| Header inner cap | `max-w-7xl` (1280px) | unchanged |
| Sticky docs sidebar | `sticky top-14`, 20px gap under the 36px header | gap closes when header is 56px |
| Sticky TOC | same | same |
| Docs two-column at `lg` | correct | unchanged |
| Docs three-column at `xl` | correct | unchanged |
| Prose column measure | 14px/16px type, comfortable at 320px | unchanged |
| Code blocks | scroll inside their box | unchanged |
| Tables | wrap, no overflow | unchanged |
| MCP playground | two-column at `md`, JSON contained | unchanged |
| Contact form | stacked, 16px inputs | submit joins the 44px treatment |
| Footer | links 16px high | rows padded to 44px |
| Page-level overflow guard | `html, body { overflow-x: clip }` | unchanged |
| Vertical rhythm | default Tailwind spacing scale | unchanged |

One restored value, one control-size change, one footer padding change. Nothing
else moves.

## LAY-1 — The header is the one layout change

**Serves:** MF-003

The header bar must measure 56px, which is what `h-14` declares and what the
sticky asides' `top-14` already assumes. Two halves of one contract currently
disagree; restoring the header aligns them.

**Effect at each viewport:**

| Viewport | Header today | After | Content area change |
|---|---|---|---|
| 320x568 | 36px | 56px | −20px (512px remaining) |
| 375x812 | 36px | 56px | −20px |
| 430x932 | 36px | 56px | −20px |
| 768x1024 | 36px | 56px | −20px |
| 1024x768 | 36px | 56px | −20px |
| 1280x800 | 36px | 56px | −20px |
| 1440x900 | 36px | 56px | −20px |
| 1920x1080 | 36px | 56px | −20px |

The cost is 20px of viewport on every screen. On the smallest supported screen
(320 × 568) that is 3.5% of the height. That is the *intended* design cost, and
the alternative — a header that does not fit its own wordmark, logo and three
controls comfortably — is worse. It also stops the content from jumping when
navigating between a page whose header fits in 36px and one where the badge makes
it 38px.

**Accepted trade-off, stated plainly:** this is the only change in the run that
makes a screen *smaller*. It is justified because 56px is the declared design,
because every sticky offset already assumes it, and because 36px was never a
choice — it was a compilation accident.

## LAY-2 — Layout that must not change, with its evidence

Every row was measured at baseline. These are the checks the implementation must
pass unchanged.

| Property | Measured today | Evidence source |
|---|---|---|
| Horizontal overflow | 0 of 80 probes; `scrollWidth === innerWidth` | `probe-report.json` |
| Reflow at 320px | no overflow, on every route | 30 phone probes |
| Dense reference page | wraps, no overflow at any width | 8 probes on `/docs/0.1.0/reference` |
| Prose type | `p` 14px, `li` 16px, `h1` 24→30px, `code` 12px, `pre` 13px | font probe per viewport |
| Heading order | no skips on any route | `probe-report.json` |
| Nested slugs | `/docs/0.1.0/guides/scopes` at 320px | screenshot `baseline-docs-guides-scopes-320x568.png` |
| Code containment | block scrolls, inline wraps | `overflow-x: clip` + `overflow-wrap: anywhere` |
| Playground JSON | contained at 320px | preset-driven probes |
| Sidebar/TOC visibility | `lg` / `xl` handovers correct | screenshots at 1024/1280 |
| Desktop cap | `max-w-7xl` at 1440 and 1920 | screenshots |
| Dark mode | complete OKLCH set on `.dark` | `globals.css` |

## LAY-3 — Why no new layout primitives

Deliberately **not** introduced, each with a reason:

| Candidate | Why not |
|---|---|
| Container queries | Every existing breakpoint is a viewport breakpoint and the layouts are viewport-driven; introducing container queries would create two competing systems |
| A spacing scale in `@theme` | Would restyle the desktop site, which is out of scope and would need design sign-off |
| A type scale | Same — and the current ad-hoc utilities are the project's convention |
| Grid for the docs reader | The current flex + sticky approach works and is measured correct |
| `100svh`/`100dvh` for page layout | Only appropriate for the search overlay (ENH-003), not for the page itself, which scrolls naturally |
| Safe-area insets (`env(safe-area-inset-*)`) | Not needed: no fixed bottom bars, and the header is at the top. Noted as a follow-up if a bottom bar is ever added |

## LAY-4 — The one place a new unit appears

`100dvh` in the search overlay (ENH-003). Justification: the defect being fixed
is that the overlay's height exceeded the viewport. `vh` is the wrong unit on
mobile because it does not account for collapsible browser chrome — using `vh`
would fix today's symptom and leave the same class of bug for tomorrow. `dvh`
tracks the dynamic viewport.

This is a *unit choice within an existing utility*, not a new layout system, so
it does not contradict LAY-3.

## LAY-5 — Footer padding

**Serves:** MF-006

Footer links currently render 16px high. They must become ≥ 44px rows. Two ways:

- **Padding the links** (`py-3` giving 44px+): grows the footer's height.
- **Keeping visual size and adding a hit area**: does not grow the footer.

Recommended: padding on the links, because a footer is at the end of the
document where extra height costs nothing, and padding is the honest fix — a
44px row is genuinely easier to tap than a 16px glyph with an invisible hit area.
The visual density changes slightly (more space between footer links) and that is
acceptable and arguably an improvement.

## Layout risk statement

The layout work is **one restored value plus one footer padding change**. The
risk is therefore concentrated in ENH-002 (restoring compilation), not in the
layout proposals themselves. If the restored `h-14` is correct — and it is,
because it is a single Tailwind utility with a documented value — then the layout
after this run is the layout that was declared before the gitignore accident.

The genuine risk is **collateral**: restoring compilation restores *every*
utility in the ignored directory at once, not only the nine we measured as
missing. Several of those (`gap-*`, `text-*`, `px-*`) already compile from other
files, so they are already in effect. But some may not be, and those will change
the rendering of `src/components/site/` beyond the three defects documented.

**This is why the implementation phase must diff screenshots across all 80 probes
rather than only checking the three target measurements.** The plan in Phase 7
carries that requirement, and it is the single most important verification step
in the run.
