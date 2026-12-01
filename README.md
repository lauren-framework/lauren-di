<p align="center">
  <img src="https://raw.githubusercontent.com/lauren-framework/lauren-assets/refs/heads/main/framework/lauren-logo-only.png" width=40%></img>
</p>
<div align="center">
  <h1><i>lauren-di</i></h1>
</div>
<p align="center">
    <em>lauren-di: a standalone dependency-injection container for Python &mdash; explicit registration, typed scopes, lifecycle hooks and opt-in module visibility, standard library only, no runtime dependencies.</em>
</p>
<p align="center">
<a href="https://github.com/lauren-framework/lauren-di/actions/workflows/tests.yml?query=branch%3Amain+event%3Apush">
    <img src="https://github.com/lauren-framework/lauren-di/actions/workflows/tests.yml/badge.svg?branch=main&event=push" alt="Tests">
</a>
<a href="https://github.com/lauren-framework/lauren-di/actions/workflows/lint.yml?query=branch%3Amain+event%3Apush">
    <img src="https://github.com/lauren-framework/lauren-di/actions/workflows/lint.yml/badge.svg?branch=main&event=push" alt="Lint">
</a>
<a href="https://github.com/lauren-framework/lauren-di/actions/workflows/docs.yml?query=branch%3Amain">
    <img src="https://github.com/lauren-framework/lauren-di/actions/workflows/docs.yml/badge.svg?branch=main" alt="Documentation">
</a>
<a href="https://github.com/lauren-framework/lauren-di/actions/workflows/release.yml">
    <img src="https://github.com/lauren-framework/lauren-di/actions/workflows/release.yml/badge.svg" alt="Release">
</a>
<a href="https://github.com/lauren-framework/lauren-di/actions/workflows/codeql.yml?query=branch%3Amain">
    <img src="https://github.com/lauren-framework/lauren-di/actions/workflows/codeql.yml/badge.svg?branch=main" alt="CodeQL">
</a>
<a href="https://github.com/lauren-framework/lauren-di/blob/main/pyproject.toml">
    <img src="https://img.shields.io/badge/python-3.10%20%E2%80%93%203.15-blue.svg" alt="Supported Python versions">
</a>
<a href="https://github.com/lauren-framework/lauren-di/blob/main/LICENSE">
    <img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License: MIT">
</a>
<a href="https://github.com/astral-sh/ruff">
    <img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json" alt="Ruff">
</a>
<a href="https://github.com/astral-sh/ty">
    <img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ty/main/assets/badge/v0.json" alt="Checked with ty">
</a>
<a href="https://mypy.readthedocs.io/en/stable/">
    <img src="https://img.shields.io/badge/types-mypy-blue.svg" alt="Checked with mypy">
</a>
<a href="https://github.com/j178/prek">
    <img src="https://img.shields.io/badge/pre--commit-prek-FAB040.svg?logo=pre-commit&logoColor=white" alt="prek">
</a>
</p>

---

**Documentation**: <a href="https://lauren-framework.github.io/lauren-di/" target="_blank">https://lauren-framework.github.io/lauren-di/</a>

**Source Code**: <a href="https://github.com/lauren-framework/lauren-di" target="_blank">https://github.com/lauren-framework/lauren-di</a>

---

## For AI Agents & Coding Assistants

The public surface is mirrored for coding agents. Both mirrors are generated
from `lauren_di.__all__` and gated in CI (`nox -s llms_check`), so neither can
describe a version of the library that no longer exists.

| Resource | What it contains |
|---|---|
| [`llms.txt`](llms.txt) | The map &mdash; what the library is, the minimal example, one line per public symbol |
| [`llms-full.txt`](llms-full.txt) | The corpus &mdash; one section per public symbol, with signature, runnable example and error codes |
| [`AGENTS.md`](AGENTS.md) | Agent rules, by-task lookup, file ownership, common errors, definition of done |
| [`CLAUDE.md`](CLAUDE.md) | Conventions, commands, golden rules |
| [`skills/`](skills/) | The project's own agent skill: [`skills/lauren-di/SKILL.md`](skills/lauren-di/SKILL.md) holds the domain rules a generic guide cannot know |

---

`lauren-di` is the DI core of the [lauren](https://lauren-py.dev) framework,
extracted so it can be used on its own. It does **one** thing &mdash; dependency
injection. There is no ASGI layer, no routing, no extractors, no scheduler and
no module-graph compiler. It is built on these ideas:

* **Explicit.** Nothing is discovered by import side effects. A provider exists
  because `container.register(...)` or `register_custom(...)` said so.
* **Validated before it is used.** `compile()` rejects a missing dependency, a
  cycle, a scope that would outlive its dependency or a hidden provider; `resolve()`
  only dispatches.
* **Typed.** `py.typed` ships in the wheel, `resolve` is overloaded so a class
  token returns an instance of that class, and `mypy --strict` and `ty` both
  check the package.
* **Standard library only.** `dependencies = []`; every extra is contributor-only.
* **Parity with the framework.** Shared behaviour is identical to `lauren/_di`,
  and every divergence is recorded and justified (see the [design notes](docs/design.md)).

## Features

- **Explicit registration.** `container.register(...)` and friends; nothing is
  discovered by import side effects.
- **Typed scopes.** `Scope.TRANSIENT < Scope.REQUEST < Scope.SINGLETON`, with a
  compile-time rule that a consumer may not outlive the instance it receives.
- **Extensible scopes.** Declare your own ladder (`ScopeSet` of `ScopeDef`s, or
  `ScopeSet.from_enum(...)` over an enum you already have) and open a scope at a
  named level with `container.scope(level=...)`; `Scope` stays the default
  three-level ladder and nothing is added to it.
- **Scope contexts.** `async with container.scope() as scope:` owns a request
  cache and tears its instances down on exit.
- **Lifecycle hooks.** `@post_construct` / `@pre_destruct`, fired in MRO order.
- **Custom providers.** `use_value`, `use_class`, `use_factory`, `use_existing`,
  plus `Token` for bindings that are not classes.
- **Multi-bindings.** `multi=True` registrations resolve as `list[T]`.
- **Opt-in module visibility.** `owning_module` + `set_visible`; leave it alone
  and you get a flat registry.
- **Build-time overrides.** Per-build `OverridePlan`s, isolated by `ContextVar`.
- **A real error catalogue.** One `DIError` base, stable `code` strings,
  machine-readable `detail` mappings.

## Requirements

- Python 3.10 or newer (3.10 &ndash; 3.15 are tested).
- No runtime dependencies.

## Installation

```bash
pip install lauren-di
```

or, with [uv](https://docs.astral.sh/uv/):

```bash
uv add lauren-di
```

## Quick start

```python
import asyncio
from lauren_di import DIContainer, Scope, injectable

@injectable()
class Config:
    dsn = "sqlite:///app.db"

@injectable()
class Session:
    def __init__(self, cfg: Config) -> None:      # constructor injection
        self.dsn = cfg.dsn

@injectable(scope=Scope.REQUEST)
class UserRepo:
    session: Session                              # class-body field injection

async def main() -> None:
    container = DIContainer()
    for cls in (Config, Session, UserRepo): container.register(cls)
    assert (await container.resolve(Config)).dsn == "sqlite:///app.db"   # singleton
    async with container.scope() as scope:
        repo = await scope.resolve(UserRepo)      # request-scoped
        assert repo.session.dsn == "sqlite:///app.db"

asyncio.run(main())
```

Resolution is asynchronous because construction may be (`__init__` can be sync,
but providers, factories and lifecycle hooks may all await). `Config` and
`Session` are singletons, so resolving `Config` twice hands back the same object
and `Session` reads one `dsn`. `UserRepo` is `Scope.REQUEST`, so it exists only
inside `async with container.scope()`: each scope builds its own instance and
tears it down on exit. `startup()` fires `@post_construct` hooks; `shutdown()`
tears everything down in reverse creation order.

## Custom providers

A binding that is not a class you can annotate gets a `Token` and one of four
recipes &mdash; `use_value`, `use_class`, `use_factory`, `use_existing`:

```python
import asyncio
from typing import Annotated
from lauren_di import DIContainer, Inject, Token, injectable, use_factory, use_value

DB_URL = Token("db_url")
POOL = Token("pool")

@injectable()
class Repo:
    pool: Annotated[dict, Inject(POOL)]

async def main() -> None:
    container = DIContainer()
    container.register_custom(use_value(provide=DB_URL, value="postgres://app"))
    container.register_custom(
        use_factory(provide=POOL, factory=lambda url: {"url": url}, injects=[DB_URL])
    )
    container.register(Repo)
    container.compile()
    assert (await container.resolve(Repo)).pool == {"url": "postgres://app"}

asyncio.run(main())
```

Tokens match by identity, so two `Token("db")` calls are two unrelated keys. See
[Custom providers](docs/guides/custom-providers.md).

## Testing with overrides

An `OverridePlan` swaps a provider for the duration of one build, without touching
the application's registrations:

```python
import asyncio
from lauren_di import DIContainer, OverridePlan, ProviderOverride, Token, building_with, use_value

CLOCK = Token("clock")

async def main() -> None:
    plan = OverridePlan({CLOCK: ProviderOverride(CLOCK, "value", value="2024-01-01")})
    with building_with(plan):              # wraps construction, not resolution
        container = DIContainer()
        container.register_custom(use_value(provide=CLOCK, value="now"))
        container.compile()
    assert await container.resolve(CLOCK) == "2024-01-01"

asyncio.run(main())
```

The plan is carried in a `ContextVar`, so concurrent tests building containers
cannot see each other's overrides. See [Testing and overrides](docs/guides/testing.md).

## Documentation

Everything ships in this repository, and the same pages are published at
<https://lauren-framework.github.io/lauren-di/>:

- [Getting started](docs/getting-started.md) — install, first container, first
  provider, first scope.
- [Providers and injection](docs/guides/providers.md) — constructor and
  class-body injection, `Token` bindings, multi-bindings.
- [Scopes and lifecycle](docs/guides/scopes.md) — the scope ordering, request
  caches, `@post_construct` / `@pre_destruct`.
- [Bring your own scope](docs/guides/bring-your-own-scope.md) — your own ladder,
  an enum you already have, a library's own scope type.
- [Custom providers](docs/guides/custom-providers.md) — `use_value`,
  `use_class`, `use_factory`, `use_existing`.
- [Testing and overrides](docs/guides/testing.md) — per-build `OverridePlan`s,
  isolated by `ContextVar`.
- [Hosting in a framework](docs/guides/hosting.md) — the twelve obligations
  of a host adapter, the close point, the synchronous bridge.
- [Recipes](docs/recipes.md) — complete programs for the jobs people actually wire.
- [Visibility](docs/visibility.md) — opt-in module boundaries.
- [Errors](docs/errors.md) — the catalogue behind `DIError`.
- [Troubleshooting](docs/troubleshooting.md) — start from the error you are holding.
- [Async and concurrency](docs/concurrency.md) — event loops, tasks, threads and what
  the request cache does not promise.
- [Design notes](docs/design.md) — why the rules are what they are, and the five
  recorded divergences from the framework.
- [Reference](docs/reference.md) — every public symbol, generated from
  `lauren_di.__all__`.
- [Migrating from the framework](docs/migration.md) — moving a container out of
  `lauren`.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for the boundary test that decides whether a
feature belongs here, and for the gates a patch must pass. One command proves a
checkout shippable &mdash; the default gate (lint, typecheck, tests under the coverage
floor, build_check, prek):

```bash
uv sync --extra dev       # once: the dev extra pins ruff, mypy, ty and prek exactly
uv run nox                # the default gate
uv run nox -s ci          # everything CI runs
uv run nox -l             # list every session
```

| Session | What it does |
|---|---|
| `lint` | `ruff check` + `ruff format --check` over code, tests, scripts, examples and the PRD checker; never writes |
| `format` | `ruff format` + `ruff check --fix`; the one mutating session |
| `format_check` | `ruff format --check` alone, for hooks |
| `typecheck` | `ty check` over the package, scripts and tests, then `mypy --strict` over the package |
| `tests` | the whole suite on 3.10 &ndash; 3.15, with branch coverage and the `fail_under` floor |
| `tests_unit` | `tests/unit` only, no coverage (alias: `unit`) |
| `tests_integration` | `tests/integration` only, no coverage (alias: `integration`) |
| `coverage` | the suite once, with the floor and terminal, XML and HTML reports |
| `build` | `uv build` into a clean `dist/` |
| `build_check` | clean, build, `twine check --strict`, and an archive-content check |
| `prek` | every git hook over the whole tree |
| `clean` | remove build, coverage and cache artefacts |

The project's own gates (`typing`, `examples`, `parity`, `docs`, `docs_contract`,
`llms_check`, `prds`, `prds_evidence`, `release_test`) are listed in
[CONTRIBUTING.md](CONTRIBUTING.md).

## Licence

MIT — see [LICENSE](LICENSE).
