# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Python 3.15 joins the test matrix and the classifiers, and becomes the primary
  interpreter for single-version sessions (lint, typecheck, docs, release);
  3.10–3.14 stay required.
- `ResolutionScope.scope()` opens a **child scope**: any depth, a read-through
  cache (an ancestor's `REQUEST` instance is reused, only what a level creates is
  cached and torn down there) and `values` inherited by copy. New members
  `parent`, `depth` and `child_scopes()` report the chain (PRD 15, D-64 … D-66).
- Configurable nesting depth: `DIContainer(max_scope_depth=N)` is the container
  policy and `scope(max_depth=N)` narrows one subtree. Unlimited when both are
  `None`; an over-deep call raises `LifecycleViolationError`
  (`reason: "depth_exceeded"`) before anything is constructed, and a value below
  1 or a widened subtree raises `LifecycleConfigError` (D-67).
- `ResolutionScope.close()` closes the children nobody closed first, deepest
  first, so an instance is never torn down while a scope that reads through it is
  still resolvable (D-68). Both the close walk and the cache lookup are loops, so
  a 2,000-level chain resolves and closes without touching the interpreter's
  stack.
- **A documentation website** in `website/`: a Next.js site that serves the
  markdown in `docs/` at version-tagged URLs (`/docs/<version>/<page>`), shows a
  version badge and switcher, and freezes old releases as snapshots. Every page
  is copyable as markdown — a "Copy page" control, a raw endpoint at
  `/api/docs/<version>/<page>.md`, a per-version `bundle.md` and baked static
  copies — plus a read-only MCP endpoint at `/api/mcp` and an `llms.txt` index,
  so a human, a phone and a coding agent read the same source. Pages keep the
  address they have in the repository (`docs/guides/scopes.md` is
  `/docs/<version>/guides/scopes`), and the repository's `CHANGELOG.md` is
  served as the changelog page rather than copied into `docs/`. `sitemap.xml`,
  Open Graph/Twitter metadata, footer pages (terms, privacy, info, contact) and
  a mobile gate (`bun run check:mobile`, Playwright, no horizontal overflow at
  320/375/414 px) are included; `bun run typecheck`, `build`, `check:mobile` and
  `check:seo` all pass. The intake navigation is `docs/_nav.json`.
- The site is **deployed at <https://lauren-di.lauren-py.dev>** (Netlify project
  `lauren-di-docs`, `force_ssl` on, Let's Encrypt certificate for
  `*.lauren-py.dev`). `nox -s website` is the gate that proves the build and the
  two browser checks before a deploy, and `.github/workflows/website.yml` runs it
  in CI.
- `DEPLOYMENT.md`: how to build, gate, deploy (Netlify at
  `https://lauren-di.lauren-py.dev`, or the Cloudflare/Wasmer static export),
  add the logo, release a version and roll back.

- **Extensible scopes** (PRD 16, D-71 … D-84). A scope is anything with a `name`, a
  `rank` and a `carrier` (the `runtime_checkable` protocol `ScopeLike`); `ScopeDef`
  is the ready-made value object, `ScopeSet` a validated, frozen ladder
  (`ScopeSet.from_enum(...)` over an enum you already have, `aliases=` mapping a
  library's own scope type onto a level, `default=`), and `Carrier` says where an
  instance lives (`CONTAINER`, `NODE` or `NONE`). `DIContainer(scopes=...)` takes the
  ladder; `scope(level=...)` opens a node at a named level and
  `ResolutionScope.level` reports it. `Scope` stays the default ladder
  (`lauren_di.types.DEFAULT_LADDER`) and keeps `TRANSIENT = 0` / `REQUEST = 1` /
  `SINGLETON = 2`, gaining `name`, `rank` and `carrier`.
- New `LifecycleConfigError` reasons `invalid_ladder`, `unknown_scope`,
  `level_order` and `level_not_node`, and `LifecycleViolationError`
  `level_not_open`.
- `docs/guides/bring-your-own-scope.md`, `examples/11_custom_scope_ladder.py` and
  a "Custom levels" section in `docs/guides/scopes.md`; the host-adapter examples
  open a configured level (`LAUREN_DI_UNIT_LEVEL`, `HostUnit(level=...)`) instead of
  assuming `request`.

### Changed

- `ResolutionScope.__aexit__` is annotated `-> Literal[False]` instead of `-> bool`.
  It always returned `False` and never swallowed an exception; the narrower type says
  so, which lets a type checker see that a `return` inside `async with scope:` ends the
  function. It still satisfies `AsyncContextManager`, so no caller changes.
- The package moved to a `src/` layout and the build back end is now Hatchling
  (`src/lauren_di`). The import name, the wheel contents and the public API are
  unchanged; the sdist now contains exactly `src/lauren_di`, `LICENSE`, `README.md`,
  `CHANGELOG.md` and `pyproject.toml`.
- Contributor tooling: `ty` replaces `pyright` as the second type checker (mypy
  `--strict` stays), `prek` runs the git hooks, `uv` creates the nox environments, and
  the nox sessions follow the `python-project` standard names
  (`tests_unit` / `tests_integration` with `unit` / `integration` kept as aliases;
  `format` now writes and `format_check` checks). See `AGENTS.md` for the full list and
  the recorded deviations.
- A scope is resolved against the container's ladder at `register()`, not at
  decoration: `@injectable(scope=X)` stores `X` unexamined and a scope that is not a
  level, alias or name of the ladder raises `LifecycleConfigError`
  (`reason: "unknown_scope"`). Before, a foreign `IntEnum` member was accepted,
  cached nowhere and torn down never.
- `Provider.scope`, `InjectableMeta.scope`, `CustomProvider.scope` and
  `ProviderOverride.scope` are typed `ScopeLike`; `Provider.scope` is always a level
  of the container's own ladder. `InjectableMeta` and `CustomProvider` gain
  `scope_defaulted`, so an omitted scope means the *ladder's* default.
- The runtime dispatches on the declared carrier, not on membership in `Scope`:
  a node-carried instance is cached at the nearest ancestor-or-self whose level is
  the one its provider declares (identical to before on the default ladder, which has
  one node level). `strict_request_scope` applies to every node level and its error
  names the provider's level.
- The `unknown_scope` message names a foreign enum member as `Type.MEMBER`, lists the aliases the
  ladder holds the same way, and says how to map it (`aliases={Type.MEMBER: '<level>'}`); a
  mistyped level name gets a `did you mean` suggestion.
- Scope names in `DIScopeViolationError` messages and `detail` come from the ladder's
  `name`; the message for a generator provider on an untracked level now reads
  "cannot use the transient scope".
- `lauren_di.__all__` grows from 38 to 42 names (`Carrier`, `ScopeLike`, `ScopeDef`,
  `ScopeSet`).

### Deprecated

- `Scope.label`: use `scope.name` (or `str(scope)`); removed in the next major
  version. It still returns the same string and emits no warning.
- Testing a scope with `is Scope.X` in your own code: use
  `scope.carrier is Carrier.CONTAINER`.
- `max_scope_depth` as the primary way to bound nesting: use `scope(level=...)` and
  the ladder's order. The cap is not removed; it is the backstop for a valid order
  repeated too deep.

### Fixed

- Netlify builds of the documentation website failed with "Your publish
  directory was not found at: /opt/build/repo/website/website/.next". `publish`
  is resolved relative to `base`, so `base = "website"` plus
  `publish = "website/.next"` produced `website/website/.next`; it is now
  `.next`. The `netlify.toml` comment and `DEPLOYMENT.md` claimed the opposite
  rule and are corrected; `netlify build --dry` prints the resolved path, so the
  fix is checkable locally.
- The root `.gitignore` pattern `site/` is now anchored as `/site/`. Unanchored,
  it also matched `website/src/components/site/`, which had two consequences: all
  fourteen shell components of the documentation website were absent from version
  control, so a clean clone could not build it; and Tailwind 4 (which honours
  `.gitignore`) never scanned them, so every utility class used only in those
  files was missing from the compiled CSS. `globals.css` also registers the
  directory with `@source "../components/site"`, so the stylesheet no longer
  depends on version-control state. `test_gitignore_contract.py` gained two
  tests — no ignore rule may hide application source, and the fourteen files must
  stay tracked — and its in-test matcher learned leading-slash anchoring.
- `nox -s lint` covers `website/scripts`. `prek run --all-files` formats every
  `*.py` in the tree, but `RUFF_TARGETS` did not name the site's Python tooling,
  so the two gates disagreed: `lint` reported a formatted tree while the commit
  hook reformatted `website/scripts/release_docs.py`, and the next full `nox` run
  failed over a file nobody had edited. The target list now includes it, which is
  what the existing `test_lint_and_format_check_the_same_corpus` contract was
  written to prevent; that file was formatted once as a catch-up.
- The documentation website is usable on phones: the header renders at its
  declared height, both navigation drawers fit the viewport, the search dialog
  fits a short landscape viewport (`max-h-[calc(100dvh-2rem)]`) instead of
  opening off-screen, every non-inline control meets a 44x44 touch target, and
  `prefers-reduced-motion` is honoured. The touch floors use Tailwind's
  `pointer-coarse:` variant, so pointer-driven geometry is byte-identical to
  before; `check-mobile.mjs` asserts all of it.

### Documentation

- `prds/16-extensible-scopes.md` specifies **extensible scopes**: `ScopeDef` /
  `ScopeSet` / `Carrier` replace the closed enum, `Scope` stays the default
  ladder with `TRANSIENT = 0` / `REQUEST = 1` / `SINGLETON = 2`, and an
  application declares its own levels per container. It measures the four
  defects that motivate it — the enum cannot be subclassed, a foreign scope
  compiles and is then cached nowhere and torn down never, the narrowing rule
  reads a foreign rank as "wider than everything", and the error path raises
  `AttributeError` — with D-71 … D-84 in the register, D-77 (which node caches a
  new instance) recorded as open for review. Implemented in this release.
- `docs/guides/scopes.md`'s "Nested scopes" section is rewritten around the
  child-scope semantics and gains "Capping the depth"; both examples execute in
  `nox -s docs_contract`.
- `prds/15-nested-resolution-scopes.md` specifies the semantics, the measured
  cost (flat ~3.3 µs per cache-hit resolve to depth 1,000; 462 B per level) and
  the alternatives weighed, with D-64 … D-70 in the register.

## [0.1.0] - 2026-11-21

First public release: the dependency-injection core of the `lauren` framework,
extracted into a standalone package that does nothing but dependency injection.

### Goals delivered (PRD 01 §2)

Each goal below has an acceptance signal from PRD 01 §2, and each signal is now
checked in CI rather than asserted here.

| Goal | What shipped, and where it is checked |
|------|--------------------------------------|
| G1 | `lauren-di` installs and `import lauren_di` works in a fresh venv with nothing else on the path — `tests/packaging/test_wheel.py` |
| G2 | The §5.2 quickstart runs in a bare process with no `lauren` import — `tests/integration/test_quickstart.py` |
| G3 | The familiar vocabulary ships unchanged (`injectable`, `Scope`, `Token`, `Inject`, `Depends`, `use_*`, `DIContainer`, `Provider`, `InjectableMeta`) — `tests/unit/test_public_api.py` |
| G4 | `dependencies = []`, and every `Requires-Dist` in the wheel is `extra ==`-gated — `tests/packaging/test_wheel.py` |
| G5 | `requires-python = ">=3.10"` with CI on 3.10 – 3.14 — `tests/unit/test_noxfile_contract.py` |
| G6 | `py.typed` ships and both strict type checkers pass over the public surface — `nox -s typecheck typing` |

### Added

- `DIContainer` with explicit registration (`register`, `register_class`,
  `register_instance`, `register_value`, `register_factory`, `register_alias`,
  `register_custom`), compile-time validation (`compile`) and async resolution
  (`resolve`).
- `@injectable()` on classes and functions, with optional `scope`, `provides`
  and `multi` arguments, plus `injectable_meta()` for read-only inspection.
- `Scope` (`TRANSIENT` < `REQUEST` < `SINGLETON`) with the compile-time
  narrowing rule: a consumer may not outlive the instance it receives.
- `ResolutionScope` (via `DIContainer.scope()`) owning the request cache and
  reverse-creation-order teardown.
- Lifecycle hooks `@post_construct` / `@pre_destruct`, fired in MRO order
  (bases first on startup, subclasses first on teardown) for every scope.
- Custom-provider recipes `use_value`, `use_class`, `use_factory`,
  `use_existing`; `Token` for non-class bindings; `Inject`, `OptionalDep` and
  the spelling alias `Depends`.
- Multi-bindings (`multi=True`) resolved as `list[T]`, and single-provider
  guarantees for non-multi tokens.
- Build-time overrides: `OverridePlan`, `ProviderOverride`, `building_with`,
  `active_override_plan`, with per-build activation isolated by `ContextVar`.
- Opt-in module visibility: `owning_module`, `set_visible`, `grant_visible`,
  `visible_in` and `explain()` diagnostics; `None` keeps the flat registry.
- Error catalogue under a single `DIError` base, each with a stable `code`,
  a `detail` mapping, `to_payload()` and `as_json()`.
- Standard library only, `py.typed`, Python 3.10 – 3.14.

### Documentation

- `README.md` with a runnable quickstart and an explicit list of what the
  library does *not* do.
- An MkDocs site (`docs/`) in the PRD 01 §9 layout: `index.md`,
  `getting-started.md`, `guides/{providers,scopes,custom-providers,testing}.md`,
  plus `visibility.md`, `errors.md`, `migration.md` and a `reference.md` that is
  generated from `lauren_di.__all__` and the docstrings; built in strict mode by
  `nox -s docs`.
- `llms.txt` (the index: every public symbol named, every link resolvable) and
  `llms-full.txt` (one section per public symbol, with a runnable example), both
  enforced in CI by `scripts/check_llms_full.py`.
- `scripts/check_docs_contract.py` treats the docs as tests: nav integrity,
  compilable code blocks, executed `run` blocks, API coverage, and a freshness
  check that fails when `docs/reference.md` is not what the generator would
  write.
- `CONTRIBUTING.md` with the "is this DI?" boundary test from §3, the parity
  requirement and the two documentation gates, and `CLAUDE.md` / `AGENTS.md`
  describing this package's conventions and invariants for coding agents.

[Unreleased]: https://github.com/lauren-framework/lauren-di/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/lauren-framework/lauren-di/releases/tag/v0.1.0
