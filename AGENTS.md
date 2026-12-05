# AGENTS.md — Instructions for Coding Agents

This repository accepts contributions from AI coding agents (Claude Code,
Cursor, Aider, Codex, Continue). This file is the authority: the invariants for
anyone changing this repository, and the entry point for agents that follow the
[agents.md][agents-md] convention. `CLAUDE.md` is the Claude-specific companion and
points back here. When the two disagree, this file wins; when either disagrees with
the code, the code wins and both files are out of date.

[agents-md]: https://agents.md

## What this project is

`lauren-di` is a dependency-injection container for Python 3.10+, distributed as
`lauren-di`, imported as `lauren_di`. Standard library only, PEP 561 typed,
zero runtime dependencies.

It does dependency injection and nothing else. There is no ASGI or HTTP layer,
no request objects, no routing, no extractors, no configuration loader, no
scheduler and no module-graph compiler. A patch that needs any of those is out
of scope for this package, however reasonable the feature sounds.

## Quick start

```bash
uv sync --extra dev            # once: installs the package editable plus the pinned tools
uv run prek install            # once: the fast-commit / slow-push git hooks

# Direct pytest, inside the synced environment (`source .venv/bin/activate`, or prefix `uv run`):
pytest -q                      # full suite: 1312 tests (1287 on 3.10); +60 parity with ../lauren-framework
pytest tests/unit -q           # one layer
pytest -k "visibility" -q      # one topic

uv run nox                     # THE gate: lint, typecheck, tests, build_check, prek
uv run nox -l                  # every task the project defines
uv run nox -s ci               # everything CI runs
```

`nox` is the canonical runner and CI runs the same sessions with the same
arguments, so local green means pipeline green. `uv run nox` is the command that
proves the project shippable; `nox -s ci` additionally runs the project's own
gates (typing fixtures, examples, parity, docs, PRD corpus). Keep the dev
environment to the `dev` extra: installing `docs` into it adds `click`, which is
one of the example apps' pinned distributions, and
`tests/examples/test_apps_manifest.py` then compares a partial install with the
recorded closure.

## Ground rules

1. **Run `uv run nox` before proposing a patch, and `nox -s ci` before merging
   one.** The default gate runs lint, typecheck (ty and mypy), the 3.10–3.15
   matrix with the coverage floor, the build and archive check, and the git
   hooks; `ci` adds the typing fixtures, examples, parity, the llms/docs/PRD
   corpus contracts and the docs build. A patch that fails either is not finished.
2. **Never weaken a gate to make a run green.** No lowering `fail_under`, no
   deleting or `xfail`-ing an assertion, no blanket `# noqa`, no narrowing a
   session to the tests that pass, no `--no-verify`. The difference between a
   fixed check and a hidden one does not show up in a diff, so this rule is
   absolute.
3. **No runtime dependencies.** `dependencies` in `pyproject.toml` stays empty.
   Test and docs tooling belongs in the `dev` / `docs` / `release` extras.
4. **Do not hand-edit generated files.** `llms-full.txt` comes from
   `docs/reference.md` via `python scripts/build_llms_full.py`; `site/` comes from
   `nox -s docs`; `dist/` comes from `nox -s build`; `uv.lock` is never committed
   (see the deviations table). `.gitignore` covers the
   artefacts and caches, but **not** `docs/reference.md` or `llms-full.txt`: they
   are reviewed in the diff and checked by CI, so they are tracked like source.
   `tests/unit/test_gitignore_contract.py` fails if either half stops being true.
5. **Public API is a contract.** `lauren_di.__all__` has 38 names. Adding one
   means also documenting it in `docs/reference.md` (regenerate the page),
   regenerating `llms-full.txt`, and passing `nox -s llms_check`. Removing or
   renaming one is a breaking change and needs a CHANGELOG entry.
6. **Tests are async-aware but not pytest-asyncio-based.** Drive coroutines with
   `helpers.run(...)`; do not add `async def test_*` functions.
7. **Error codes are API.** Each exception subclasses `DIError` and carries a
   stable `code`. Renaming a code breaks callers; treat it as a major change.

## Library conventions (PRD 01 §9)

Four rules shape every patch. They are not style preferences: each is checked
somewhere, and the check is named so that a disagreement between the rule and
the code is a bug in one of the two.

1. **Standard library only.** `dependencies = []` in `pyproject.toml`, and the
   only extras are contributor-only (`dev`, `release`, `docs`). A patch that
   needs a third-party import is out of scope, not a packaging decision.
   *Checked by* `tests/packaging/test_wheel.py` and
   `tests/packaging/test_no_framework_imports.py`.
2. **No HTTP vocabulary.** No `Request`, `Response`, headers, cookies, bodies,
   status codes, routes, controllers, extractors or ASGI scopes — not in the
   code, not in `__all__`, and not in a docstring that would teach a reader to
   expect one. Runtime values arrive as an opaque `values` mapping.
   *Checked by* `tests/unit/test_non_goals.py`.
3. **`__all__` discipline.** `lauren_di.__all__` *is* the public surface: 38
   names, sorted, with `RUF022` enforcing the order. Adding a name is a
   three-artefact change in one commit — `__all__`, `docs/reference.md`
   (regenerated), `llms-full.txt` (regenerated) — and removing or renaming one
   is a breaking change with a CHANGELOG entry.
   *Checked by* `tests/unit/test_public_api.py` and `nox -s llms_check
   docs_contract`.
4. **Parity with the framework.** `lauren_di` is the standalone extraction of
   `lauren/_di`, so shared behaviour stays identical: a divergence is either a
   bug here or a deliberate improvement recorded in PRD 08's matrix with a
   written justification *before* it ships. Review against
   `../lauren-framework`; `tests/parity/` is the automated gate (PRD 08).

## Toolchain and sessions

`uv` owns environments and builds, `nox` owns the tasks, `ruff`, `ty` and `mypy`
check the code, `pytest` + `coverage.py` run and measure the suite, `prek` moves the
fast checks to the commit, and GitHub Actions runs the same sessions. `noxfile.py` is
the only place a check's command line exists: hooks and workflows call sessions, not
tools.

The twelve standard session names are spelled exactly like this in every file that
mentions them:

| Session | Does | In the default gate |
|---|---|---|
| `lint` | `ruff check` + `ruff format --check`, never fixing | yes |
| `format` | `ruff format` + `ruff check --fix`, mutating | no |
| `format_check` | `ruff format --check` alone, for hooks | no |
| `typecheck` | `ty check` (package, scripts, tests), then `mypy --strict` (package) | yes |
| `tests` | the full suite on 3.10 – 3.14 with branch coverage and the `fail_under` floor | yes |
| `tests_unit` | `tests/unit` only, no coverage (alias `unit`) | no |
| `tests_integration` | `tests/integration` only, no coverage (alias `integration`) | no |
| `coverage` | the suite once, floor enforced, terminal + XML + HTML reports | no |
| `build` | `uv build` into a clean `dist/` | no |
| `build_check` | clean, build, `twine check --strict`, and `scripts/check_dist.py` on both archives | yes |
| `prek` | `prek run --all-files`: every git hook over the whole tree | yes |
| `clean` | remove build, coverage and cache artefacts | no |

`uv run nox` (equivalently `nox`) runs the default gate: `lint`, `typecheck`,
`tests`, `build_check`, `prek`. `nox -s ci` runs everything CI runs.

This repository's own gates, each of which exists because a defect once slipped past
the standard ones, and each of which is a thirteenth-and-later session name:

| Session | Why it exists |
|---|---|
| `typing` | `mypy --strict` and `ty` over the PRD 01 §5.4 consumer fixtures, plus a negative run that must still reject `number: int = await container.resolve(Config)` |
| `examples` | the framework host apps under `examples/apps/`, each with its pinned requirements and a verified dependency closure |
| `parity` | the behaviour matrix against the sibling `lauren-framework` checkout (PRD 08); an absent checkout is an error |
| `docs` | `mkdocs build --strict`, then the rendered pages are read back |
| `docs_contract` | docs-as-tests: nav, links, code blocks, API coverage, `docs/reference.md` freshness |
| `llms_check` | `llms-full.txt` and `llms.txt` still match `lauren_di.__all__` |
| `prds` | `prds/check_consistency.py` over the PRD corpus |
| `prds_evidence` | re-run the evidence probes behind the `E-nnn` citations and diff their transcripts |
| `website` | type-check, build and HTTP-gate the Next.js site in `website/` (`tsc`, `next build`, Playwright mobile check, SEO check) |
| `release_test` | build, validate, install the wheel into a scratch directory and import it |
| `ci` | the aggregator |

Pre-standard names stay as aliases (`unit` = `tests_unit`, `integration` =
`tests_integration`). One name changed meaning: `format` used to be a *check* with
`-- --apply` to write; it is now the mutating session, and `format_check` is the check.

## Deviations from the `python-project` standard

This project adopted the standard as a hybrid: the choices that were already
load-bearing here stay, the missing gates were added, and every difference is listed
so that the next reader does not "fix" one by accident. Changing any of these is a
decision for the project owner.

| Standard says | This repository | Why |
|---|---|---|
| `uv.lock` committed, `--frozen` everywhere | **no lockfile is committed**; `uv.lock` is in `.gitignore`; no session or workflow uses `--frozen` | owner decision. ruff, mypy, ty and prek are pinned **exactly** in the `dev` extra instead, so a tool release cannot redden a green branch; everything else floats within its lower bound. `uv run` regenerates `uv.lock` locally; never commit it. |
| tooling in a `[dependency-groups] dev` group | contributor tooling in the `dev`, `release` and `docs` **extras** | PRD 01 §5.1 documents exactly these three extras and `tests/packaging/test_wheel.py` asserts the key set. Every `Requires-Dist` line in the wheel is `extra ==`-gated. Hooks therefore call `uv run --extra dev <tool>`. |
| `requires-python >=3.11` | `>=3.10` | the library supports 3.10 – 3.14 and the matrix, classifiers and floor are tied together by `tests/unit/test_noxfile_contract.py` |
| coverage floor 81 | `fail_under = 85.0`, `precision = 2` | the measured figure is ~89 %, and the gate was already a ratchet at 85; it only moves up |
| `.python-version` committed | not committed (ignored) | the primary interpreter is `PRIMARY_PYTHON` in `noxfile.py`, which the CI pins are tested against |
| `tests` runs everything | `tests` and `coverage` pass `--ignore=tests/parity` | parity needs the sibling checkout and has its own session; a gate that changes its answer depending on that checkout is not a gate |
| three workflows | `tests.yml`, `lint.yml`, `docs.yml`, `codeql.yml`, `stale.yml`, `release.yml` | the extra gates above each have a job; `tests` stays a per-interpreter matrix (`--python`) for parallelism |
| ruff `select` core set | additionally `C4`, with `E501`, `RUF001-003` and `RUF023` ignored | pre-existing, each with its reason in `pyproject.toml` |
| ruff excludes only `.cache` | also `prds/evidence` and the vendored `src/lauren_di/_typing/forwardref.py` | the evidence probes are *cited* byte-for-byte by the PRDs and re-run by `prds_evidence`; the vendored file is kept comparable with its upstream |
| ty includes `src`, `scripts`, `tests` | the same, **minus** `tests/typing` and `tests/typing_negative` (checked as explicit targets by `typing`) and the vendored `forwardref.py`; `examples/` is not type-checked | the fixtures are `reveal_type` probes, the negative fixture must stay red; the examples need ~20 host frameworks installed |
| ty only | `ty` **and** `mypy --strict` | mypy was already the strict gate and its `resolve`-overload checks are tested (`tests/unit/test_resolve_contract.py`); pyright is gone. pyright-only rules (`reportPrivateUsage`, `reportUnnecessaryIsInstance`, `reportConstantRedefinition`) are no longer enforced; the one finding pyright had open (`_ScopeCache` calling bare `dict.__contains__`) was fixed at its cause rather than dropped |
| `# ty: ignore` nowhere | ~60 line-scoped `# ty: ignore[rule]` in `tests/` and 5 in `src/` | deliberate-misuse tests (a `str` where a `type` is required, a function as a `resolve` token) and callables ty cannot see through; each names its rule, none is blanket |
| sdist includes tests | sdist is `src/lauren_di`, `LICENSE`, `README.md`, `CHANGELOG.md`, `pyproject.toml` | the tests need `prds/`, `examples/` and `docs/` to mean anything, so a partial copy would fail |
| release publishes with Trusted Publishing | release is **hardened but not changed**: tag == version assertion, tests + lint re-run as reusable workflows, SHA-pinned actions, `contents: write` isolated in its own job, artefacts uploaded | the owner configures PyPI Trusted Publishing and the `pypi` / `testpypi` environments themselves; nothing here publishes |
| `MANIFEST.in` shipped | none (Hatchling) | the sdist list lives in `[tool.hatch.build.targets.sdist]` |

Checks that cannot run in every environment, and what happens instead: `parity` and
`prds_evidence` need the pinned `lauren-framework` checkout (CI clones it; locally a
missing checkout is an error, or pass `--allow-missing-reference` to `parity`);
`examples` needs network access to install the host frameworks; `prek` needs a git
repository (it reads the index); `release_test -- --upload` needs TestPyPI credentials
and is never run by an agent.

## Where to look first

| Question | File |
|---|---|
| What is being built next, and how is "done" proved? | `GOALS.md` |
| What does the public surface promise? | `prds/01-product-definition-and-public-api.md` |
| Why does registration behave this way? | `prds/02-core-container-and-provider-registration.md` |
| Scope rules and lifecycle ordering | `prds/03-scopes-lifecycle-and-disposal.md` |
| Tokens, recipes, multi-bindings | `prds/04-custom-providers-tokens-and-multi-bindings.md` |
| Every exception and its `detail` keys | `prds/05-compile-time-validation-and-errors.md` |
| Why visibility works the way it does | `prds/06-module-visibility-decision-record.md` |
| Overrides and test isolation | `prds/07-testing-overrides-and-isolation.md` |
| Symbol-by-symbol migration notes | `prds/08-framework-compatibility-and-migration.md` |
| How resolution is implemented | `src/lauren_di/_container.py` |
| How the project is checked | `noxfile.py`, `.pre-commit-config.yaml`, `.github/workflows/` |
| What does this project's own skill say? | `skills/lauren-di/SKILL.md` (contract: `skills/README.md`) |
| The whole library in one file, for a model with no file access | `llms-full.txt` (map: `llms.txt`) |

The design records in `prds/` are the *reason* the code looks the way it does.
Read the relevant one before changing behaviour; the docstrings cite them.

## Invariants you must not break

- `compile()` validates, `resolve()` dispatches — never move validation into the
  request path.
- `Scope.TRANSIENT < Scope.REQUEST < Scope.SINGLETON`: a consumer may not outlive
  its dependency.
- `@post_construct` runs bases-first, `@pre_destruct` runs subclasses-first;
  hook methods need distinct names across a hierarchy.
- `Inject(token)` is `Annotated` metadata only — as a default value it injects
  nothing.
- `OptionalDep(token)` is valid only inside `use_factory(injects=...)`.
- Visibility is opt-in and, once switched on, container-wide.
- `building_with(plan)` wraps registration, not resolution.
- Teardown collects `DestructError`s and continues; it never aborts early.
- `resolve`, `startup` and `shutdown` are coroutines; `compile` and `scope` are
  not.

## Patch checklist

- [ ] Behaviour change has a test that fails before the fix and passes after.
- [ ] `uv run nox` is green, and so is `nox -s ci` before merge.
- [ ] New or changed public name is documented in `docs/reference.md` and
      `llms-full.txt` is regenerated.
- [ ] `CHANGELOG.md` has an entry under `## [Unreleased]` for any user-visible change.
- [ ] No new runtime dependency, no new `# noqa`, no lowered threshold.
- [ ] Commit message says why, not just what.
