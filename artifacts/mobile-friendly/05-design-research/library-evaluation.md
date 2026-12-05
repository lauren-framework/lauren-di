<!-- mf:status=DONE -->
# Library evaluation

Whether any new library should be introduced. The answer is **no**, and this
document records the evaluation so the decision is auditable rather than assumed.

## Governing constraint

The project instructions are explicit: extend the existing stack before adding a
dependency. For the website this is reinforced by `netlify.toml` building with
`bun install`, `package.json` having a pinned dependency set, and the repository's
Python side holding `dependencies = []` with a standard-library-only rule.

So the bar for a new dependency is high: it must solve something the existing
stack cannot.

## What was evaluated

### E1 — A touch-target utility library

**Candidates:** `postcss-pxtorem`-style plugins, `tailwindcss-touch`, bespoke
plugins.

**What we need:** ≥ 44px hit areas at touch widths without changing fine-pointer
geometry.

**Finding:** Tailwind 4 already has everything required.
- `pointer-coarse:` (or a width variant) for the conditional,
- `min-h-11` / `size-11` for the dimension,
- the `@theme` block for a token if one were wanted.

**Decision: not adopted.** The existing stack expresses this in one class. A
plugin would add a dependency to save a variant name.

### E2 — A headless UI library for the drawer/search

**Candidates:** Radix (already present), Headless UI, Ark UI, Base UI.

**Finding:** Radix is already the base for all 13 primitives, and R8 documents
that it already provides focus trapping, title announcement, Escape and backdrop
dismissal. The drawer/search defects are geometric, not behavioural. Swapping
libraries would rewrite correct behaviour to fix an incorrect height.

**Decision: not adopted.** Explicitly counterproductive.

### E3 — `tailwind-merge` replacement or configuration

**Candidate:** replacing `tailwind-merge` with a Tailwind-4-native variadic
merger, or extending its config.

**Finding:** the class-merging behaviour observed (caller's `w-72` displacing the
component's `w-3/4`) is *correct* behaviour for a merger — it cannot know which
class exists in the stylesheet. The fix belongs at the cause (make `w-72` exist),
not at the merger.

**Decision: not adopted.** The merger did its job; the input was wrong.

### E4 — `prefers-reduced-motion` helper

**Candidates:** `react-reduced-motion`, `use-prefers-reduced-motion`.

**Finding:** R3 establishes that honouring the CSS media query is a conforming
solution. A CSS rule needs no JavaScript, works before hydration, and cannot
flash. A React hook would introduce a hydration boundary for a pure styling
concern.

**Decision: not adopted.** CSS is the right layer.

### E5 — A viewport/breakpoint hook

**Candidate:** using the existing `useIsMobile`, or adding a better one.

**Finding:** `use-mobile.ts` exists and has **no importers**. All responsive
branching is CSS. Introducing JS breakpoint detection would (a) risk hydration
mismatch, (b) break the property that orientation reflow has no stale state, and
(c) add a second source of truth for layout.

**Decision: not adopted; the existing hook should be deleted** (ENH-007).

### E6 — A component/e2e test framework

**Candidates:** Vitest + Testing Library, Playwright Test, Storybook.

**Finding:** the project already has Playwright as a dev dependency and uses it
in `scripts/check-mobile.mjs` and `scripts/check-seo.mjs`. Those scripts are the
existing verification mechanism, and this run's harnesses
(`shoot.mjs`, `interact.mjs`, `geometry.mjs`) follow the same pattern with no new
dependency.

A proper test framework would be a genuine improvement — but it is a separate
decision with its own dependency, configuration, CI wiring and maintenance, and
it is not required to fix or verify anything in this run.

**Decision: not adopted here; recorded as a recommended follow-up.** Adding it
would also mean the run's verification no longer rests on the same tool the
project already trusts.

### E7 — `dvh` polyfill

**Candidate:** a PostCSS plugin emitting `vh` fallbacks for older browsers.

**Finding:** `dvh` is supported in all current browsers (Chrome 108+, Safari
15.4+, Firefox 101+). The application already requires a modern engine
(Next.js 16, React 19, Tailwind 4). A polyfill would add a dependency to support
browsers the rest of the stack already excludes.

**Decision: not adopted.** If a fallback were wanted, a `max-height:
calc(100vh - 2rem)` preceding the `dvh` declaration is a two-line CSS answer that
needs no dependency.

## Summary

| # | Evaluated | Decision | Reason |
|---|---|---|---|
| E1 | Touch-target utility | **Not adopted** | Tailwind 4 expresses it in one class |
| E2 | Alternative headless UI | **Not adopted** | Radix is present and behaviourally correct |
| E3 | Replace `tailwind-merge` | **Not adopted** | The merger was correct; the input was not |
| E4 | Reduced-motion hook | **Not adopted** | CSS is the correct layer; no JS needed |
| E5 | Viewport hook | **Not adopted** (delete existing) | CSS-only branching is why reflow works |
| E6 | Test framework | **Deferred, recommended** | Real improvement, separate decision |
| E7 | `dvh` polyfill | **Not adopted** | Supported; two-line CSS fallback if needed |

**Net new dependencies for this run: zero.**

This is not conservatism for its own sake. In every case the existing stack
already provides the capability, and the defect being fixed was a configuration
accident rather than a missing capability. The one genuine gap — automated
component testing — is recorded rather than smuggled in.

## Follow-up recommendations (not part of this run)

1. **Adopt a component test runner** (Playwright Test is the natural choice given
   Playwright is already present) so `scripts/check-*.mjs` assertions can grow
   into a real suite.
2. **Delete `website/src/hooks/use-mobile.ts`** if no importer appears; it is dead
   code that invites a future JS-layout regression.
3. **Add `motion-reduce` coverage to the gate** once the CSS rule lands, so a new
   animated component does not silently bypass it.
4. **Consider `env(safe-area-inset-*)`** only if a fixed bottom bar is ever
   introduced; not needed today since nothing is pinned to the bottom edge.
