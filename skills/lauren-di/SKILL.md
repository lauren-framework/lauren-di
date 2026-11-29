---
name: lauren-di
description: "Work inside the lauren-di repository, a standalone async dependency-injection container for Python (import name lauren_di, standard library only) — its public API contract, scope and lifecycle invariants, the PRD-driven documentation corpus, the parity gate against the lauren framework, and its uv/nox toolchain. Use when asked to add or change a provider, scope, lifecycle hook, override, error code or public symbol in lauren_di, fix a resolution or teardown bug, change docs/reference.md, llms.txt or llms-full.txt, write or fix a test or example host adapter, explain why a nox session or CI job is red, or prepare a lauren-di release."
---

# lauren-di

The project-specific half of working in this repository. The generic toolchain — uv, nox,
ruff, ty, mypy, pytest, coverage, prek, Hatchling, GitHub Actions — is documented in
`AGENTS.md` (the authority) and `CONTRIBUTING.md`; this file holds what is true *here* and
cannot be derived from a standard.

## Activate this skill when

- The task touches `src/lauren_di/`, `tests/`, `docs/`, `prds/`, `scripts/`, `examples/`,
  `noxfile.py`, `pyproject.toml`, the hooks or a workflow.
- A gate is red and someone wants to know why.
- A public name, an error code or a scope rule is being added, renamed or removed.
- A release is being prepared (the owner publishes; an agent never does).

Skip it for questions that have nothing to do with this repository's code or toolchain.

## The invariant that decides most arguments

`uv run nox` is the definition of green: `lint`, `typecheck`, `tests` (3.10 – 3.14, branch
coverage, `fail_under` floor), `build_check` and `prek`. `uv run nox -s ci` adds the
project's own gates. **A gate is never weakened to get green** — no lowered `fail_under`,
no deleted or `xfail`ed assertion, no blanket `# noqa` or `# ty: ignore`, no narrowed
session. If a check cannot run here, say which one and why; an unrun check is a limit on
the claim, never a pass.

## Domain notes

### What the package is for

`lauren_di` does dependency injection and nothing else: explicit registration, typed
scopes, lifecycle hooks, opt-in module visibility, build-time overrides and a stable error
catalogue. It is the standalone extraction of the framework's `lauren/_di`, standard
library only (`dependencies = []`). It must never learn what a request is: there is no
HTTP vocabulary (`Request`, `Response`, headers, cookies, routes, extractors, ASGI scopes)
in code, in `__all__`, or in a docstring that would teach a reader to expect one — runtime
values arrive as an opaque `values` mapping (`tests/unit/test_non_goals.py`). "Is this DI?"
is the first question about any feature; `CONTRIBUTING.md` has the ten-question test.

### The public surface

`lauren_di.__all__` is the contract: 38 names, kept sorted (`RUF022`). Importable is not
public — everything under a leading-underscore module (`_container`, `_scope`, `_custom`,
`_overrides`, `_decorators`, `_errors`, `_typing`) is internal even when `__init__`
re-exports a name from it. Adding a public name is **one commit** touching `__all__`,
`docs/reference.md` (regenerate with `python scripts/build_reference.py`), `llms-full.txt`
(`python scripts/build_llms_full.py`) and the PRD 01 symbol table, then
`nox -s llms_check docs_contract docs`. Removing or renaming one is a breaking change with a
`CHANGELOG.md` entry. Every exception subclasses `DIError` and carries a stable
snake-case `code`; **codes are API**, so test the code, not the message.

### Invariants a plausible change could break

- `compile()` validates, `resolve()` dispatches. Validation never moves into the request
  path. `compile` and `scope` are synchronous; `resolve`, `startup` and `shutdown` are
  coroutines, and `await` is the only resolution API (no sync resolution in v1).
- `Scope.TRANSIENT < Scope.REQUEST < Scope.SINGLETON`: a consumer may not outlive its
  dependency, so a singleton depending on a request-scoped provider is a compile error.
- `@post_construct` runs bases-first, `@pre_destruct` subclasses-first; hook method names
  must be distinct across a hierarchy. Teardown never aborts: it collects `DestructError`s,
  keeps disposing in reverse creation order, and returns them.
- A child scope (`ResolutionScope.scope()`, PRD 15) reads through to its ancestors but caches
  and tears down only what *it* created. The close walk and the cache lookup are loops, not
  recursion, so a 2,000-level chain must still resolve and close.
- `Inject(token)` is `Annotated` metadata only — as a default value it injects nothing.
  `OptionalDep(token)` is valid only inside `use_factory(injects=...)`. `Depends[X]` is `X`
  itself and belongs in annotation position only (`tests/docs/test_depends_spelling.py`).
- Visibility is opt-in; once any `set_visible`/`grant_visible` call switches it on it is
  container-wide and undeclared modules fail closed. `building_with(plan)` is read when the
  container is *constructed*, so construct inside the block.
- A divergence from the framework is a bug here unless PRD 08's matrix records it with a
  written justification *before* it ships (`tests/parity/`).
- `resolve` has two overloads (`type[T] -> T` and `str | Token -> Any`) so mypy and ty both
  reject `number: int = await container.resolve(Config)`. Do not widen either; `nox -s
  typing` turns that regression red. A function used as a token needs `cast(Any, fn)`.

### The expensive and the fragile paths

- `tests` on five interpreters plus `tests/packaging/` (which builds a real wheel) is the
  slow part of the default gate; use `tests_unit` / `tests_integration` or `pytest -k` in the
  inner loop.
- `examples` installs ~20 host frameworks from `examples/apps/*/requirements.txt`, constrained
  by `examples/apps/constraints.txt`, and needs network access. Keep the dev `.venv` to the
  `dev` extra: with the `docs` extra installed, `click` is present and
  `tests/examples/test_apps_manifest.py` compares a partial install with the recorded closure.
- `parity` and `prds_evidence` need the pinned `../lauren-framework` checkout, and the
  checkout must be clean; CI clones the SHA pinned in the workflows. Both pins must move
  together, and moving them means re-recording `prds/evidence/output/`.
- `prds/evidence/` is **cited evidence**: ruff, prek and every formatter leave it
  byte-for-byte alone (`extend-exclude`, `--force-exclude`, the hook `exclude`). Never
  reformat a probe or hand-edit a transcript.
- `docs/reference.md` and `llms-full.txt` are generated and tracked; `site/`, `dist/` and
  `uv.lock` are never committed. `tests/unit/test_gitignore_contract.py` checks both halves.
- The documented test count in `AGENTS.md` is a claim `tests/unit/test_documented_test_count.py`
  checks: adding or removing a test means updating that line in the same commit.

### Known gaps, written down

- **PRD 16 (extensible scopes) is a draft.** `Scope` is still the closed three-member enum;
  `ScopeDef`, `ScopeSet` and `Carrier` do not exist yet. Do not document them as shipped.
- No release has been published, so there is no PyPI badge and no Codecov upload; the owner
  configures Trusted Publishing and the `pypi` / `testpypi` environments.
- No lockfile is committed (a deliberate deviation): the pinned tools are the `==` entries in
  the `dev` extra, and everything else floats within its lower bound.
- `examples/` is linted and formatted but not type-checked, and pyright's
  `reportPrivateUsage` / `reportUnnecessaryIsInstance` rules are no longer enforced.

## Working here

```bash
uv sync --extra dev             # once
uv run prek install             # once: fast hooks on commit, ty and unit tests on push
uv run nox                      # the default gate
uv run nox -s tests -- -k scope # extra arguments are appended after `--`, never substituted
uv run nox -s ci                # everything CI runs
```

- A behaviour change arrives with a test that fails without it, and a `CHANGELOG.md` entry
  under `## [Unreleased]`. Read the relevant PRD in `prds/` before changing behaviour; the
  docstrings cite them (`PRD 02 §5.6`).
- Tests set `pytestmark = pytest.mark.unit` or `.integration` and drive coroutines with
  `helpers.run(...)`; pytest-asyncio is deliberately not a dependency.
- Coverage failing means a missing branch, not a threshold to lower: the floor only moves up.

## Definition of done

1. `uv run nox` is green, and the output was actually seen; `uv run nox -s ci` before merge.
2. `CHANGELOG.md` has an entry under `## [Unreleased]` if user-visible behaviour changed.
3. `AGENTS.md`, `CLAUDE.md`, `llms.txt`, `llms-full.txt` and this skill agree with the change.
4. `git status --short` shows no `uv.lock`, no stray `dist/`, and no `.cache/`.
5. Anything that could not be checked — no network, no `../lauren-framework`, a missing
   interpreter — is stated, with the error, rather than reported as a pass.
