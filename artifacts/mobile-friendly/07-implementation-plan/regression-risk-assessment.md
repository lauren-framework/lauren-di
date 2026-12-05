<!-- mf:status=DONE -->
# Regression risk assessment

What could go wrong, how likely it is, how it would be detected, and what
prevents it.

## Risk register

| ID | Risk | Likelihood | Impact | Detection | Mitigation |
|---|---|---|---|---|---|
| R-01 | Restoring compilation changes rendering beyond the four documented findings | **High** | Medium | step-2 screenshot diff | Step 2 exists solely for this; investigate any unexpected diff |
| R-02 | Enlarging touch targets changes desktop geometry | Medium | Medium | 1280/1440/1920 screenshot comparison | Conditional hit-area approach; explicit AC-4.9 |
| R-03 | `h-11 w-11` fails to override `size-9` silently | **High** (if done naively) | Medium | measure the built control | AC-4.7; measured `tailwind-merge` behaviour |
| R-04 | Anchoring `site/` breaks the mkdocs gitignore contract | Low | High | `test_gitignore_contract.py` | AC-1.3, AC-1.4 |
| R-05 | `@source` path wrong, silently reintroducing the defect | Medium | High | built-CSS grep | AC-2.1–2.5; path relative to stylesheet |
| R-06 | Search fix breaks Radix behaviour | Low | High | manual + probe | Do not touch behaviour; R8 confirms it is correct |
| R-07 | `dvh` causes resize jitter during scroll | Low | Low | visual | Confined to a modal; noted in R5/R6 |
| R-08 | Larger controls break the 320px header layout | Medium | Medium | 320px screenshot | Verify at 320; badge already hidden below `sm` |
| R-09 | Deleting `use-mobile.ts` breaks an unseen importer | Low | Medium | typecheck + build | Re-grep immediately before deleting (AC-7.4) |
| R-10 | Lint config change hides real errors | Medium | Medium | compare counts before/after | Compare `npx eslint src scripts` totals |
| R-11 | Enlarging footer rows makes the footer look unbalanced | Medium | Low | visual | Accepted; padding is the honest fix |
| R-12 | A gate is weakened to get green | Low | **Critical** | diff review | Explicitly forbidden; restated in the report |
| R-13 | Netlify build differs from local build | Low | High | `git status` + deploy preview | AC-1.2 proves the files are in the tree |

## Detailed analysis of the three that matter

### R-01 — collateral from the restore (the main risk)

**Why it is likely.** Tailwind has been ignoring 14 files. Every utility in them
was invisible. Most reappear without consequence because the same utility is used
somewhere tracked — but not all. Measured examples where a class in the ignored
directory was silently dropped: `h-14`, `size-8`, `w-64`, `size-3.5`, `w-72`,
`w-80`, `max-h-[400px]`, `max-w-[85vw]`, `max-w-[90vw]`, plus the `sm:gap-4` /
`sm:px-6` pair in the header. Any other utility unique to those files will
activate for the first time.

**Why the impact is only Medium.** The declarations are the *intended* design, so
activating them moves the UI toward its design, not away. The risk is surprise,
not damage — e.g. a spacing class that was silently absent now applies and shifts
a layout the team had grown used to.

**How it is contained.** Step 2: rebuild and diff all 80 screenshots with **no
edits**. Anything that changes is attributable to the restore alone. This is the
only point in the run where that separation is possible, which is why it is a
dedicated step rather than folded into the first edit.

### R-03 — the `size-*` override trap

**Why it is dangerous.** It fails silently in the most misleading way: the class
list looks correct (`size-9 h-11 w-11`), the DOM has what looks like an override,
and desktop looks fine (36px is intended there). Only a measurement at touch width
reveals that the target is still 36px.

**Evidence it is real.** Measured with the project's own `tailwind-merge`:

```
twMerge('size-9', 'h-11 w-11')  ->  'size-9 h-11 w-11'    (both survive)
twMerge('size-9', 'size-11')    ->  'size-11'             (correct)
```

**How it is contained.** AC-4.7 forbids `h-11 w-11` on icon buttons, and AC-4.1/
AC-4.5 verify by measurement. The lesson generalises: in this codebase, verify
class changes by measuring the rendered box, never by reading `className`.

### R-05 — the `@source` path

**Why it is likely to go wrong.** R1 specifies `@source` paths are relative to the
**stylesheet**, not the project root. `globals.css` is at `website/src/app/`, so
the correct specifier is `../../components/site`. A wrong path produces no error —
Tailwind simply scans nothing and the defect persists silently.

**How it is contained.** The verification is the built CSS (AC-2.1–2.5), not the
presence of the directive. And because step 1 already fixes the cause, a wrong
`@source` path would not reintroduce the defect — it would only remove the
defence-in-depth. That ordering is deliberate.

## Risks inherent to the approach

| Approach risk | Assessment |
|---|---|
| Restore-then-raise (rather than redesign) | Low risk, because it does not invent design. The main risk is R-01. |
| Two-step visual changes (geometry, then sizes) | Slightly more commits, much better attribution. Net risk reduction. |
| CSS-only responsive strategy retained | Removes an entire class of risk (hydration, stale state, JS measurement). |
| No new dependencies | Removes supply-chain, build-time and bundle risks. |

## Risks of *not* doing the work

| If deferred | Consequence |
|---|---|
| MF-001 | A `git clean`, fresh clone or CI checkout loses the entire site shell; the deployed site becomes unreproducible; every future change to those components is invisible to review |
| MF-002/003/004 | Header cramped, drawers at 47% width on every page |
| MF-005 | Every phone user cannot use search |
| MF-006 | Continued mis-taps, worst on the device class that needs the most help |
| MF-007/008 | Two accessibility failures persist |
| MF-009 | No usable CSS/JS lint gate |

The asymmetry is stark: the work is small and bounded; deferral risks losing the
application's entire shell.

## Verification gates (where each risk is caught)

| Gate | Catches |
|---|---|
| Step-2 screenshot diff | R-01, R-11 |
| Desktop screenshot comparison at 1280/1440/1920 | R-02 |
| `tailwind-merge` measurement | R-03 |
| `test_gitignore_contract.py` | R-04 |
| built-CSS grep | R-05 |
| `interact.mjs` geometry probes | R-06, R-07 |
| 320px screenshots | R-08 |
| `tsc --noEmit` + build | R-09 |
| `npx eslint src scripts` before/after counts | R-10 |
| diff review | R-12 |
| `git ls-tree` | R-13 |

Every risk in the register has at least one named check that would catch it. No
risk is accepted without detection.

## The one risk that has no technical check

**R-12: weakening a gate to get green.** No command detects it. The project's
rules forbid lowering `fail_under`, deleting assertions, adding `# noqa` /
`eslint-disable`, or narrowing a session to the tests that pass — precisely
because such a change is indistinguishable from progress in a diff.

Mitigation is process, not tooling: each commit is scoped so the diff is small
enough to read, and the Phase 11 report states explicitly what was and was not
changed in any gate file (`check-mobile.mjs`, ESLint config, pyproject).

## Summary

| Risk level | Count | Items |
|---|---|---|
| Critical impact | 1 | R-12 (process-only) |
| High impact | 4 | R-04, R-05, R-06, R-13 |
| Medium impact | 6 | R-01, R-02, R-03, R-08, R-09, R-10 |
| Low impact | 2 | R-07, R-11 |

The highest-likelihood risk (R-01) is contained by a dedicated verification step
with no code change. The highest-impact risks are all configuration changes with
direct, cheap checks.
