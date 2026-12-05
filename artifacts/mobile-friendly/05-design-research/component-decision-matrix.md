<!-- mf:status=DONE -->
# Component decision matrix

The decisions, scored against the criteria that actually govern this run, with
the rejected alternatives recorded.

## Criteria

| Criterion | Weight | Meaning |
|---|---|---|
| C1 Fixes the finding | required | Resolves the cited MF finding, verified by measurement |
| C2 Preserves desktop | required | Desktop geometry unchanged except the intended 56px header |
| C3 Preserves identity | required | No change to colour, type, spacing rhythm, or component structure |
| C4 No new dependency | required | Adds no package |
| C5 No new layout system | required | Does not introduce container queries, JS viewport detection, or a token scale |
| C6 Low blast radius | scored | Fewer files and components touched |
| C7 Verifiable | scored | Can be proven with the existing harnesses |
| C8 Reversible | scored | Easy to undo if it regresses |

The five "required" criteria are pass/fail: a decision failing any is rejected
outright. C6–C8 rank the survivors.

## Decisions

### D1 — How to make the site shell visible to git and to Tailwind

| Option | C1 | C2 | C3 | C4 | C5 | Verdict |
|---|---|---|---|---|---|---|
| **A. Anchor the ignore rule (`site/` → `/site/`)** | yes | yes | yes | yes | yes | **chosen (primary)** |
| B. Add `@source "../../components/site"` only | partially | yes | yes | yes | yes | **chosen (secondary)** |
| C. Rename the directory (`site` → `shell`) | yes | yes | yes | yes | yes | rejected |
| D. Add `@source not` / exclude rules | no | — | — | — | — | rejected |

**A** is the root fix: it restores both tracking and compilation.
**B** is added as defence in depth because R1's mechanism is `.gitignore`-based;
a future ignore change would silently reintroduce the defect. B alone would leave
the repository unbuildable from a clone, so it cannot be primary.

**C rejected** because renaming touches 14 files and every import, for no benefit
over anchoring, and would churn the diff that this run's review depends on.

**D rejected** — excluding paths makes the problem worse.

*C6:* A touches 1 line + `git add`; B touches 1 line. Both excellent.
*C8:* both are single-line reverts.

### D2 — How to fix the search overlay height

| Option | C1 | C2 | C3 | C4 | C5 | Verdict |
|---|---|---|---|---|---|---|
| **A. Restore `max-h-[400px]` + add a `dvh` cap on the dialog** | yes | yes | yes | yes | yes | **chosen** |
| B. Restore `max-h-[400px]` only | partially | yes | yes | yes | yes | rejected |
| C. Full-screen sheet instead of a centred dialog | yes | no | no | yes | yes | rejected |
| D. JS `visualViewport` measurement | yes | yes | yes | yes | no | rejected |

**A** gives two independent containment layers, so the failure cannot recur
through a different unbounded child. This matters because the original defect was
a single missing class — one layer is what already proved insufficient.

**B rejected** as single-layer, for exactly that reason.

**C rejected** — changes the visual identity from a command palette to a sheet.

**D rejected** on C5: JS viewport measurement is the thing that makes rotation
reflow fragile today's approach avoids.

*C7:* A is provable with `interact.mjs` at five touch widths.

### D3 — How to raise touch targets

| Option | C1 | C2 | C3 | C4 | C5 | Verdict |
|---|---|---|---|---|---|---|
| **A. Hit-area treatment in `button.tsx` + call-site fixes** | yes | yes | yes | yes | yes | **chosen** |
| B. Raise every size to 44px everywhere | yes | **no** | yes | yes | yes | rejected |
| C. Per-call-site overrides only | yes | yes | yes | yes | yes | rejected |
| D. Invisible `::before` expanded hit areas | yes | yes | yes | yes | yes | rejected |

**A** keeps fine-pointer geometry and changes the scale once.

**B rejected** on C2 — it visibly grows the desktop header and footer for a
pointer class that does not need it.

**C rejected** on C6 — ~20 scattered overrides that will drift, and the next new
button inherits nothing.

**D rejected** — untestable by element measurement (the element's box does not
grow), which conflicts with C7 and with the run's evidence-based method.

*C6:* A touches `button.tsx` + 5 call sites. Acceptable; sequenced last among the
Critical work to keep attribution clean.

### D4 — How to honour reduced motion

| Option | C1 | C2 | C3 | C4 | C5 | Verdict |
|---|---|---|---|---|---|---|
| **A. One global `prefers-reduced-motion` rule** | yes | yes | yes | yes | yes | **chosen** |
| B. Per-component `motion-reduce:` variants | yes | yes | yes | yes | yes | rejected |
| C. In-app toggle | yes | yes | no | yes | yes | rejected |
| D. Remove animation for everyone | yes | yes | no | yes | yes | rejected |

**A** is one rule that cannot be forgotten on a new component (R3 endorses
honouring the media query directly).

**B rejected** on maintainability: ~6 places to keep in sync, and a new animated
component silently bypasses it.

**C rejected** — R3 says the OS preference suffices; a toggle is unnecessary
surface and needs persistence.

**D rejected** — regresses the majority.

### D5 — How to expose the active header link

| Option | C1 | C2 | C3 | C4 | C5 | Verdict |
|---|---|---|---|---|---|---|
| **A. `aria-current="page"` + non-colour cue** | yes | yes | yes | yes | yes | **chosen** |
| B. `aria-current="true"` | partially | yes | yes | yes | yes | rejected |
| C. `aria-current="false"` on the others | no | — | — | — | — | rejected |
| D. `aria-current` without a visual change | partially | yes | yes | yes | yes | rejected |

**A** matches R4 and mirrors `docs-sidebar.tsx:57`, and the visual cue keeps the
state from being colour-only.

**B rejected** — `page` is the specific, correct value in a navigation set.

**C rejected** — R4: `"false"` is not exposed, so it adds noise without meaning;
`undefined` omits the attribute entirely.

**D rejected** — leaves the 1.4.1 colour-only failure in place for sighted users.

### D6 — Whether the two unlinted source errors get fixed here

| Option | Verdict |
|---|---|
| **A. Fix the `set-state-in-effect` errors in the touched files** | **chosen** |
| B. Suppress with `eslint-disable` | rejected — the project forbids added suppressions |
| C. Fix all three plus delete `use-mobile.ts` | chosen for the dead hook only |
| D. Leave them; scope to the lint config only | rejected |

**A**: `mobile-nav.tsx` is edited anyway, so resolving its error while there is
honest. `use-mobile.ts` has no importers, so deleting it is the honest resolution
of the third error rather than rewriting a dead hook.

**B rejected** — explicitly against the project's rules.

**D rejected** — leaving known errors in files being edited wastes the pass.

## Ranking of chosen decisions by risk

| Decision | Risk | Why |
|---|---|---|
| D1 | **low** | one-line config change; verified by `git check-ignore` and the built CSS |
| D2 | **low** | geometric, provable at five widths, behaviour untouched |
| D5 | **low** | one attribute + one class; additive |
| D4 | **low** | motion only; cannot affect layout |
| D6 | **medium** | touches lint behaviour and deletes a file; small scope, verified by the runner |
| D3 | **medium** | widest blast radius; touches the shared primitive and 5 call sites; needs the full desktop sweep |

D3 is deliberately last among the functional work, and is the only decision
requiring the complete 80-probe before/after comparison.

## What was rejected wholesale

| Rejected idea | Failed criterion |
|---|---|
| Move the `md` breakpoint so tablets get the drawer | C2 — regresses 768px laptops and landscape tablets |
| Show the TOC at `lg` | C3 — squeezes prose to ~430px |
| Use `useIsMobile` for layout branching | C5 — JS viewport detection |
| Add a type/spacing scale | C3 — restyles the desktop site |
| Full-screen sheet for search | C3 — changes the visual identity |
| Redesign the drawer | C1-adjacent — no defect to fix; it is correctly designed |
| Any new dependency | C4 |

## Verification mapping

Every chosen decision has a pass condition taken from the harnesses, not from
opinion:

| Decision | Proven by | Pass condition |
|---|---|---|
| D1 | `git check-ignore`, `git ls-tree`, built CSS grep | not ignored; 14 tracked; 9 utilities present |
| D2 | `interact.mjs`, `geometry.mjs` at 5 widths | input `top ≥ 0`; dialog `height ≤ viewport` |
| D3 | `shoot.mjs` `smallTargets`; desktop probes | counts drop; desktop unchanged |
| D4 | `grep prefers-reduced-motion` on built CSS | ≥ 1 |
| D5 | rendered DOM | active link has `aria-current="page"`, others null |
| D6 | `npx eslint src scripts` | no errors, no unused directives |
