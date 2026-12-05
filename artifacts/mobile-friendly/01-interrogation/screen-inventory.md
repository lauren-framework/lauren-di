<!-- mf:status=DONE -->
# Screen inventory

Every distinct screen state worth judging, with the viewport range over which it
appears and what changes across that range. "Screen" here means a rendered
state a user can be looking at, not a route — several routes produce more than
one screen state.

## Screens by surface

| # | Screen | Route | Trigger | Appears at |
|---|---|---|---|---|
| S1 | Home, hero + features | `/` | — | all 8 |
| S2 | Home, MCP playground idle | `/` | scroll to playground | all 8 |
| S3 | Home, MCP playground with JSON response | `/` | tap a preset | all 8 |
| S4 | Docs landing | `/docs` | — | all 8 |
| S5 | Version index | `/docs/0.1.0` | — | all 8 |
| S6 | Doc page, prose | `/docs/0.1.0/getting-started` | — | all 8 |
| S7 | Doc page, nested slug | `/docs/0.1.0/guides/scopes` | — | all 8 |
| S8 | Doc page, dense reference | `/docs/0.1.0/reference` | — | all 8 |
| S9 | Changelog page | `/docs/0.1.0/changelog` | — | all 8 |
| S10 | Info hub | `/info` | — | all 8 |
| S11 | Contact, empty form | `/contact` | — | all 8 |
| S12 | Contact, validation errors | `/contact` | submit invalid | all 8 |
| S13 | Contact, sent | `/contact` | successful submit | all 8 |
| S14 | Privacy policy | `/privacy-policy` | — | all 8 |
| S15 | Terms of service | `/terms-of-service` | — | all 8 |
| S16 | Not found | any bad URL | — | all 8 |

## Transient screens (overlays and drawers)

These are the states where mobile behaviour most often fails, because they are
positioned against the viewport rather than in the document flow.

| # | Screen | Trigger | Owner | Appears at |
|---|---|---|---|---|
| T1 | Primary nav drawer, open | tap hamburger | `mobile-nav.tsx` | <768 |
| T2 | Docs drawer, open | tap "Browse documentation" | `mobile-nav.tsx` | <1024 |
| T3 | Docs drawer, scrolled to bottom | swipe | `mobile-nav.tsx` | <1024 |
| T4 | Search dialog, empty state | tap search / ⌘K | `doc-search-dialog.tsx` | all 8 |
| T5 | Search dialog, with results | type a query | `doc-search-dialog.tsx` | all 8 |
| T6 | Search dialog, no matches | type nonsense | `doc-search-dialog.tsx` | all 8 |
| T7 | Copy dropdown | tap copy control | `doc-copy-button.tsx` | all 8 |
| T8 | Version dropdown | tap version switcher | `version-switcher.tsx` | all 8 |
| T9 | Theme menu | tap theme toggle | `theme-toggle.tsx` | all 8 |
| T10 | Toast (contact result) | submit contact | `ui/toast.tsx` | all 8 |

## Per-viewport screen shape

### 320×568 — smallest phone

- Header 36px tall; hamburger, logo, search, theme in one row; the logo and
  controls together nearly fill 320px.
- Hero CTAs measure 125×40, 154×40, 144×40 — all fit, none overflow.
- Docs pages: no sidebar, no TOC; "Browse documentation" is the only way into
  the tree.
- Tables in `/docs/0.1.0/reference` wrap; no horizontal scroll.
- T4 search dialog overflows vertically and the input starts off-screen.

### 375×812 — reference phone (most measurements taken here)

- Identical shape to 320 with more breathing room.
- T1 drawer measures 136px instead of 288px.
- T4 dialog measures 962px tall, input at `top: -74`.
- `S11` contact: form bottom at 507px, document height 813px.

### 430×932 — large phone

- Same as 375; the extra 120px does not change any decision because every
  breakpoint is at 640px or above.

### 768×1024 — tablet portrait, the `md` boundary

- Hamburger disappears, horizontal nav appears — **the transition is correct**.
- Docs sidebar still hidden (`lg:`), so "Browse documentation" remains.
- Header still 36px.
- T4 dialog still exceeds the viewport (932px content area).

### 1024×768 — tablet landscape / small laptop, the `lg` boundary

- Docs sidebar appears, "Browse documentation" disappears — correct.
- TOC still hidden (`xl:`), so no third column yet — deliberate and correct.
- Header 36px; content `max-w-7xl` not yet reached.
- Densest screen: `/docs/0.1.0/reference` shows 153 sub-44px targets.

### 1280×800 / 1440×900 / 1920×1080 — desktop

- Layout is identical across all three; `max-w-7xl` (1280px) caps the content
  column, so 1440 and 1920 differ only in surrounding whitespace.
- TOC appears at ≥1280 (`xl:`), giving the three-column reader.
- No desktop-only defect found at baseline. This is important: **the desktop
  experience is correct today and must remain pixel-comparable**, with the one
  exception of the header, which is 36px on desktop too and will become 56px.

## Screens where the baseline defect is visible

Only four screen families visibly suffer from the missing utilities:

| Screen | Visible symptom |
|---|---|
| S1–S16 (all) | header bar is 36px instead of 56px — affects every page |
| T1 | drawer is 136px wide, links squeeze |
| T2, T3 | docs drawer width is content-driven |
| T4, T6 | search dialog overflows the viewport; input off-screen in empty state |
| S7, S8, S9 | copy button is 28×28 (`size-8` absent) |

Screens unaffected but worth recording: S2–S3 (playground scrolls correctly),
S6–S9 prose (wraps correctly), S11–S13 (form is 16px and scrolls), S14–S15
(legal prose fine), S16 (not found fine).

## Screens that will need re-judgement after a fix

Because the header height changes from 36px to 56px, anything positioned
against it moves by 20px. Measured against the stylesheet:

- **`scroll-mt-24`** on markdown headings (`markdown.tsx`), 96px — generous
  enough that a 56px header still leaves the heading clear. Safe either way.
- **`sticky top-14`** on the docs sidebar aside
  (`docs/[version]/layout.tsx:53`) and the TOC aside
  (`docs/[version]/[slug]/page.tsx:102`). Both are 56px, matching the
  *declared* header. Since the header is currently 36px, these asides stick
  20px below it — a real but minor gap, visible only at `lg`/`xl`.
- **`max-h-[calc(100vh-3.5rem)]`** on the same asides — again 56px, and this
  utility *is* generated, so it already assumes the intended header height.
- **`top-14`** is generated too, and matches the declared 56px header.

So the stylesheet's *offsets* already assume a 56px header while the header
itself is 36px. The two halves of one layout contract currently disagree,
and they disagree in the direction that makes the header the outlier. Fixing
the header alone resolves the asides and the offsets at the same time — which
is the signature of a single root cause, not several.

**Correction to an earlier reading in this run:** the search dialog's `top: -75`
was initially attributed to a header-offset mismatch. It is not. The dialog is
a fixed, vertically-centred overlay with height 962px in an 812px viewport, so
centring alone gives `top = (812 − 962) / 2 = −75`. The drawer is `inset-y-0`
(full height, measured 812px), so it is unaffected by header offset entirely.
The dialog's position is a pure consequence of being taller than the viewport.
