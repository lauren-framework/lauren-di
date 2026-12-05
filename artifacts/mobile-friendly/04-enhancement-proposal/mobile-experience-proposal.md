<!-- mf:status=DONE -->
# Mobile experience proposal

What the mobile experience should be after this work, described in terms of the
user rather than the code. This is the target the proposals in this phase are
measured against.

## The governing principle

**Restore, then raise.** The application already declares a good mobile design —
a 56px header, a 288px drawer, a bounded search overlay, a 16px form. The
declarations are inert because of one repository accident. So the first job is
not to invent a mobile experience; it is to make the existing one render.

Only after that does the work raise anything: touch targets, motion preferences,
and the active-navigation state. Those are genuine improvements, and they are
deliberately separate so they can be verified separately.

The corollary is a discipline this run has already exercised: **anything that is
already correct is not touched.** 0 of 80 probes overflow; the reading
experience is good at 320px; the form does not zoom. None of that is
renegotiated.

## Target experience, by surface

### Every page — the header

Today: a 36px band, cramped, with a wordmark, hamburger, search and theme
control sharing it, and a 20px gap above the sticky docs asides.

Target:
- A **56px** bar, as declared by `h-14`, matching the `top-14` offsets the asides
  already use. At 320px this still leaves 512px of a 568px screen for content.
- Controls that are **comfortably tappable**: hamburger, search and theme at
  44 × 44 (or a 44px hit area around a 36px glyph), so the three most-used
  controls stop being mis-tap candidates.
- The **current section identifiable**, both visually and to a screen reader, so
  a visitor knows where they are without reading the page.

### Every page — the primary drawer

Today: 136px wide (36% of a 375px screen), four links in a 103px column at 24px
each, "Get started" truncating.

Target:
- **288px** on a 375px phone, capped at `85vw` so it never dominates a 320px
  screen (272px there).
- Links at least **44px tall**, full-width tappable rows, so the drawer reads as
  a list of destinations rather than a column of small text.
- The same drawer **closing on navigation**, which already works and must keep
  working.

### Docs pages — the docs drawer

Today: content width, scroller 756/826, 17 links at 36px.

Target: **320px** wide (capped at `90vw`), scrolling inside its own area, links at
44px. A visitor can find a page in a 30-page tree without precision tapping.

### Every page — search

Today: tapping search opens an overlay 962px tall in an 812px viewport, with the
input 74px above the top edge. Unusable by touch.

Target:
- The overlay **fits the viewport** at every width, with the input visible and
  focused immediately on open.
- The result list **scrolls inside the overlay**, capped at its comfortable
  height, rather than growing the overlay.
- Contained by `100dvh` rather than `100vh`, so a mobile browser's collapsing
  chrome does not push the input off screen again.
- Reachable, visible and typable **with a finger, on the first attempt** — the
  single most important outcome of this run.

### Docs pages — reading

Today: good. 14px prose, wrapping code, wrapping tables, no overflow at 320px,
nested slugs working.

Target: **unchanged**. This is the part of the product that already serves phone
users well, and the header/drawer work must not disturb it.

### Footer

Today: links 16px high.

Target: links with vertical padding giving a **44px row**, so the footer stops
being the place where taps fail. The visual density can stay similar; the hit
area grows.

### Contact form

Today: good. 16px inputs, scrollable, submit reachable with 223px of clearance
when the keyboard is up.

Target: **unchanged** except the submit button joining the 44px touch treatment.

## What "done" looks like to a user

A visitor on a 375 × 812 phone should be able to, without zooming or preciseness:

1. Open the menu and read four fully written link labels.
2. Reach any documentation page through the docs tree.
3. **Tap search, see a text field, type, and pick a result.**
4. Copy a code sample on the first tap.
5. Switch the theme.
6. Read a long reference page with tables and code, scrolling only vertically.
7. Send a contact message with the keyboard up.

A visitor on a 768px tablet should get the same, with the horizontal nav — and
should not have to aim at 32px links to use it.

A visitor on a desktop should see **exactly today's layout**, with one intended
change: a 56px header instead of 36px.

## What the user should never notice

- That the site is built on Tailwind, or that a gitignore pattern once hid a
  directory.
- Any change in colour, type, or spacing rhythm.
- Any new dependency, new breakpoint, or new layout mode.
- Any learning required: the interface they get is the interface that was always
  intended.

## Success measures

Measured with the harnesses from Phase 0/1, before and after:

| Measure | Today | Target |
|---|---|---|
| Header height, all viewports | 36px | 56px |
| Primary drawer width at 375px | 136.16px | 272–288px |
| Search input top on open (375x812) | −74.5px | ≥ 0 and visible |
| Search dialog height in 812px viewport | 962px | ≤ 812px |
| Routes with 0 horizontal overflow | 80/80 | 80/80 (no regression) |
| Copy-code control | 28 × 28 | ≥ 44 × 44 |
| Footer link row height | 16px | ≥ 44px |
| Sub-44px targets on a docs page | 38–92 | only inline prose links |
| Site components tracked in git | 0 of 14 | 14 of 14 |
| `prefers-reduced-motion` rules in CSS | 0 | ≥ 1 |
| Header links with `aria-current` | 0 of 4 | active one only |
| `npm run lint` problem count | 5,644 | 0 source errors |

## Non-goals restated

This proposal does **not** include: a visual redesign, a new component library,
changed breakpoints, client-side viewport detection, new spacing or type tokens,
a test framework, changes to machine surfaces, or legal content decisions. Each
is excluded deliberately, with reasons recorded in
`04-enhancement-proposal/enhancement-register.md`.
