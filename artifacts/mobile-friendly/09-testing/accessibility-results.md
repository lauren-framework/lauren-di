<!-- mf:status=DONE -->
# Accessibility results

Automated checks plus the manual checks the responsive work could affect. No
full WCAG audit was performed — that is the `accessibility-audit` skill's job and
is recorded as out of scope in the final report.

## Automated findings

Checked on `/`, `/docs/0.1.0/guides/scopes`, `/docs/0.1.0/reference` and
`/contact` at 390x844.

| Check | Result |
|---|---|
| `html[lang]` | `en` on every page |
| `<meta name="viewport">` | `width=device-width, initial-scale=1` on every page — no `maximum-scale`, no `user-scalable=no`, so pinch-zoom is never blocked |
| Exactly one `<h1>` per page | pass |
| Heading level skips | none |
| Inputs without an accessible name | 0 |
| Buttons/links without an accessible name | 0 |
| `<img>` without an `alt` attribute | 0 |
| `aria-current` | exactly 2 on docs routes (header "Docs" + sidebar active page), 0 elsewhere |
| Contrast | unchanged by this run; the palette was not touched |

## WCAG 2.5.8 Target Size (Minimum, AA) — 24x24 CSS px

Met. After the touch-target work the only elements below 24px in either
dimension are inline links inside prose, which 2.5.8 explicitly exempts ("the
target is in a sentence or its size is otherwise constrained by the line-height
of non-target text").

## WCAG 2.5.5 Target Size (Enhanced, AAA) — 44x44 CSS px

Met for every control on touch. Exceptions, all permitted or deliberate:

1. **Inline prose links** — the 2.5.8 inline exception applies.
2. **Desktop targets** — under a fine pointer the controls keep their original
   size (sidebar rows 32px, header nav 32px). 2.5.5 is about the target a user
   must acquire; the pointer is precise, and enlarging them would have changed
   the desktop design that this run was explicitly told not to regress. This is a
   recorded trade-off, not an oversight.

## WCAG 2.3.3 Animation from Interactions (AAA)

Met. `@media (prefers-reduced-motion: reduce)` sets every animation and
transition duration to `0.01ms` and `transform: none` on sheets, dialogs,
dropdowns and popovers, while keeping opacity so a state change remains
perceivable. Verified by emulation: opening the drawer with the setting on gives
`animation-duration: 1e-05s` and `transform: none`, against `0.5s` and a
translated matrix without it. Before the fix the built stylesheet contained the
string `prefers-reduced-motion` **zero** times.

## WCAG 1.4.1 Use of Color

`aria-current="page"` was added to the header and drawer navigation. Before,
the active section was indicated by colour alone (`text-foreground` against
`text-muted-foreground`), which fails 1.4.1 for a user who cannot distinguish
them. The sidebar already had `aria-current` and served as the reference
implementation; exactly one element carries it, and elsewhere it is `undefined`
rather than `false`.

## Text at 200%

Pass. With `html { font-size: 32px }` (200% of the 16px base) at a 390px
viewport there is **no horizontal overflow** (`scrollWidth 390 = innerWidth
390`). Layout reflows rather than clipping, which is the 1.4.4 requirement.

## Focus

| Check | Result |
|---|---|
| `:focus-visible` ring on every interactive element | present via the shared primitives (`focus-visible:ring-[3px]`) |
| Tab order reaches header controls first | pass: hamburger → home → search → theme → primary nav |
| Focus is not trapped or lost in the drawer | `Escape` closes and returns focus per the Radix dialog contract |
| Code-copy button reachable by keyboard | yes — `focus-visible:opacity-100` makes it visible when focused, which matters because it is `opacity-0` by default |

## Keyboard-operable equivalents for every pointer interaction

Every interaction driven by touch in `interaction-results.md` has a keyboard
equivalent: `Enter`/`Space` on a button, `Escape` to dismiss, `Ctrl/⌘+K` to open
search, `Tab` to traverse. Nothing in the shell requires a pointer.

## Known gaps, not fixed

- **No skip-to-content link.** A keyboard user must tab through the header on
  every page. Pre-existing, outside the responsive scope, and worth a separate
  ticket.
- **The docs search results are not announced as a live region** while typing.
  `cmdk` handles the listbox semantics, but result-count changes are not
  announced. Pre-existing.
- **`aria-current` covers the docs section only.** "Get started" and "API" both
  live under `/docs`, so marking them current as well would claim two current
  pages; they are left `undefined` deliberately.
- **Real assistive technology was not used.** All of the above is automated or
  DOM inspection. Testing with NVDA, JAWS or VoiceOver is the
  `accessibility-test-plan` skill's territory and was not attempted here.
