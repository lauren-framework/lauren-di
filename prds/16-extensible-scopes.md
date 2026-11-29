# PRD 16 — Extensible Scopes

**Status:** Implemented (2026-11-29)
**Date:** 2026-11-25 (revised 2026-11-29)
**Depends on:** PRD 01, PRD 03, PRD 05, PRD 15
**Owner PRD of:** D-71 … D-78

**Objective: no downstream library or application is constrained by the `Scope`
type.** `Scope` is a closed three-member `IntEnum`. A downstream application
whose lifetimes are `global > app > request > job > transaction` cannot say so:
the enum cannot be subclassed, a foreign enum member is accepted silently and
then cached nowhere and torn down never, and the one error path that should
explain the mistake raises `AttributeError` instead. A *library* is worse off
still: it has to pick `Scope` (and so one three-level vocabulary) for every
provider it ships, whatever ladder the application that embeds it runs.

This page specifies a declaration protocol — `ScopeLike` (three attributes),
`ScopeDef` + `ScopeSet` (the ready-made implementation) and `Carrier` (where an
instance lives) — under which the container, the compiler, the scope tree, the
override plans, the host adapters and every error message touch a scope **only
through the protocol**. `Scope` becomes one implementation of it, the default
ladder, with no privileged code path; an application or library may bring its
own enum, dataclass or `ScopeDef` and map it onto the ladder without inheriting
from, importing or being renamed by anything in `lauren_di`.

**Revision 2 (2026-11-29)** records five defects the first draft carried and one
design change. The defects: the §5.3/§5.10 example ladders ranked `app` *below*
`job`, which inverts the narrowing rule (rank rises with lifetime); an omitted
`level=` plus a strict order check would have rejected `scoped.scope().scope()`
on the default ladder, breaking PRD 15; "at most one `Carrier.CONTAINER` level"
contradicted §5.5 and §6.7; `scope(level="app")` named a container-owned level
no node can own; and `Scope` was an `Enum` in §5.2 and an `IntEnum` in §6.3. The
design change is §5.11–§5.12 and goals G9–G12: scope-type independence, a
conformance suite that proves it, and aliases so a library's scope type and an
application's ladder need not agree.

---

## 1. Problem Statement

`Scope` is referenced at **36 sites** across `lauren_di/*.py`, in four different
roles that a single three-member enum happens to satisfy today and that a fourth
level breaks in four different ways.

### 1.1 The enum cannot be extended

The obvious spelling — subclass it and add a member — is not available in
Python, because an `IntEnum` that already has members cannot be subclassed:

```text
>>> class AppScope(Scope):
...     APP = 3
TypeError: <enum 'AppScope'> cannot extend <enum 'Scope'>
```

So the only route open to an embedder is a *separate* enum whose ranks line up
with the built-in numbering by coincidence, and nothing in the library checks
that they do.

### 1.2 A foreign member is accepted silently, then cached nowhere

A standalone `enum.IntEnum` member passes every gate the library has. Measured
on `6869291` with `class AppScope(enum.IntEnum): APP = 3` and
`@injectable(scope=AppScope.APP)`:

```text
compile(): accepted (no scope error)
same instance twice in one scope? False | constructs: 2
child vs parent same? False
teardown ran? False | log: ['construct', 'construct', 'construct', 'construct']
provider scope stored: 3
```

Four constructs, **zero teardowns**. `_container.py:2023` and `:2114` dispatch on
identity — `provider.scope == Scope.SINGLETON`, `== Scope.REQUEST`, else nothing —
so a rank that is neither falls through to the uncached branch, the instance is
never stored, and `finalize_scope` never sees it. The library silently hands out
a leaking transient for a provider that asked for a lifetime.

### 1.3 …and the validation rule then reads the rank as "wider than everything"

`compile()` accepts `AppScope.APP` as a scope value and compares it numerically
(`_container.py:1513`, `for_scope > dependency.scope`). A rank of `3` is
therefore "wider than `SINGLETON`", so a singleton that depends on it is
accepted — the container blesses an edge onto an instance nothing owns.

### 1.4 The error path that should explain any of this raises `AttributeError`

`Scope.label` (`types.py:48`) is a hand-written three-key table, and
`_container.py` renders every scope in a message through it (`:609`, `:1519`,
`:1520`, `:1526`, `:1527`). A foreign member has no `label`:

```text
>>> c.compile()   # @injectable(scope=AppScope.JOB) depending on Scope.REQUEST
builtins.AttributeError: 'AppScope' object has no attribute 'label'
```

The narrowing violation is real, and the diagnostic is a `builtins.AttributeError`
rather than the `DIScopeViolationError` PRD 05 §5.6 promises. The same table
drives `__str__`, so `str()` on a custom scope is `Enum`'s version-dependent
rendering — the exact drifting behaviour PRD 03 §5.1 removed for the built-ins.

### 1.5 The lattice is ints, not levels

`Scope`'s numeric order is load-bearing and undocumented as a *protocol*
(PRD 03 §5.2): a consumer may not outlive its dependency, expressed as one
comparison. That is the correct shape for an extensible ladder, but nothing
states which properties a foreign rank must satisfy, so neither the compiler nor
a reviewer can tell a valid ladder from a coincidence.

### 1.6 The runtime has exactly three carriers, and no name for the missing ones

Whatever the declaration says, `_instantiate` knows three outcomes: the
container's singleton dict, one open scope's request cache, or nothing. PRD 15
§6.3 (D-69) refused to add a fourth *built-in* tier, correctly — but the effect
is that a downstream `app`, `job` or `transaction` level has no carrier at all.
PRD 15 §6.7 records the cost of that gap in the nesting half: a `REQUEST`
instance first touched at a grandchild is torn down when that child closes, while
the request that owns it is still running:

```text
root(1) -> job(2) -> inner(3); a REQUEST object first touched at inner:
after inner closed:  state == 'destroyed'
root then resolves:  s2 is not s   -> 2 sessions created in one request
```

### 1.7 Hosts open a scope the library cannot name

PRD 09 §5.2 makes the host adapter own the scope lifetime, and every adapter
opens the same anonymous scope: `container.scope()`. A host that wants "open the
request level now, the job level here" has one integer — `max_scope_depth`
(PRD 15 §5.6) — and no vocabulary. Nothing checks that the level a host opened is
narrower than its parent, so a second `request` level under a `request` is
indistinguishable from a legitimate one.

---

## 2. Goals

| # | Goal | Testable as |
|---|------|-------------|
| G1 | A scope is anything satisfying the `ScopeLike` protocol (`name`, `rank`, `carrier`); `ScopeDef(name, rank, carrier)` is the ready-made value object and a ladder is an ordered, validated set of them (`ScopeSet`) | `T16-01`, `T16-02` |
| G2 | `Scope` remains an `IntEnum` and the default ladder; it gains `name` / `rank` / `carrier` so it satisfies `ScopeLike`, and `@injectable(scope=Scope.REQUEST)` is unchanged and `TRANSIENT = 0` / `REQUEST = 1` / `SINGLETON = 2` stay true | `T16-03`, `T16-04` |
| G3 | A downstream application declares its own ladder and uses it in `@injectable`, `register`, `register_custom`, `Provider.scope` and override plans | `T16-05` … `T16-08` |
| G4 | The runtime dispatches on the declared **carrier**, not on membership in `Scope`, so a custom level caches and tears down at the level it declares | `T16-09`, `T16-10` |
| G5 | A scope that belongs to no ladder the container knows is rejected at registration with a `LifecycleConfigError`, never degraded to an uncached transient | `T16-11`, `T16-12` |
| G6 | A scope-tree node names its level (`scope(level="job")`), the ladder's order is checked when the node opens, and `max_scope_depth` is demoted to a backstop | `T16-13` … `T16-16` |
| G7 | Every message and `detail` payload renders a custom scope through the protocol, so no scope value can raise `AttributeError` from an error path | `T16-17`, `T16-18` |
| G8 | "Which level caches a new instance" is answered by one rule (the provider's declared level owns it), shown to coincide with today's behaviour on the default ladder, and recorded as open for review | `T16-19`, `T16-20` |
| G9 | **Independence.** The container, compiler, scope tree, overrides, host adapters and error paths read a scope only through `ScopeLike`; `Scope` is referenced in exactly its own definition and the `scopes=None` default | `T16-25`, `T16-27` |
| G10 | **Bring your own type.** A downstream `IntEnum`, `Enum`, frozen dataclass or `ScopeDef` becomes a ladder (`ScopeSet(...)`, `ScopeSet.from_enum(...)`) with the names and ranks it already has — sparse ranks allowed, no uncached level required, no inheritance from or import of a lauren-di type | `T16-26`, `T16-28`, `T16-29` |
| G11 | **A library need not know the application's ladder.** A provider may be decorated with the library's own scope type and an application maps it onto its ladder with `aliases=`; two libraries with two scope types coexist in one container | `T16-30`, `T16-31` |
| G12 | **One conformance suite.** The container's behavioural tests run unchanged against the default ladder, a four-level `ScopeDef` ladder and a downstream-enum ladder, so "works with a custom scope" is a tested property and not a claim | `T16-25` |
| G13 | The protocol is a typed, exported, `runtime_checkable` contract; its shape is pinned and growing it is a major-version change | `T16-33`, `T16-34` |

---

## 3. Non-Goals

1. **No new built-in tier.** `Scope` keeps exactly three members. D-69's refusal
   of a fourth built-in `SCOPED` tier stands untouched; this page makes the
   existing set *extensible*, it does not extend it.
2. **No per-provider `level=` keyword.** D-69 also refused that, and for a reason
   this page preserves: `compile()` reads declarations only (PRD 05 §5.4), and a
   lifetime that depends on the call site cannot be validated. A provider names a
   ladder member; the *tree* names levels at open.
3. **No ambient current-scope stack.** Refused by D-58 (PRD 09 §5.3). Resolution
   still requires an object the caller holds.
4. **No dynamic ladder mutation.** A ladder is frozen at container construction;
   `ScopeSet` is immutable and `compile()` records the ladder it validated
   against.
5. **No cross-container ladder inheritance.** A container built with
   `scopes=AppScopes` does not make that ladder the process default; a second
   container declares its own.
6. **No change to teardown order, error containment, or the `DestructError`
   surface** (PRD 03 §5.7, §5.8).
7. **No async scope factories.** A carrier is a cache; entering a scope does not
   construct anything.
8. **No renaming of `strict_request_scope`.** It keeps naming `Scope.REQUEST`;
   §5.9 covers the spelling for a ladder that has no member by that name.

---

## 4. Prior Art

Every mature DI container hit the closed-enum wall, and the ones that solved it
did so by making the *scope a registered object*, not an enum member:

| System | Default scopes | Extension point | Consequence for this design |
|---|---|---|---|
| Spring Framework | `singleton`, `prototype` | `Scope` interface + `ConfigurableBeanFactory.registerScope(name, scope)` | The reference model: a scope is a named object with a cache, registered per container |
| .NET `Microsoft.Extensions.DependencyInjection` | `Singleton`, `Scoped`, `Transient` (`ServiceLifetime` enum) | none — the enum is closed, a custom lifetime means a custom container | The failure mode this page exists to avoid: a closed enum forces downstream to fork the container |
| Google Guice | `Scopes.SINGLETON`, `Scopes.NO_SCOPE` | `@ScopeAnnotation` + `bindScope(annotation, impl)` | Declaration by marker, behaviour by binding; the two halves are separate — mirrored here by `ScopeDef` + `Carrier` |
| Jakarta CDI | `@ApplicationScoped` … | `@NormalScope` + a `Context` implementation | A custom level supplies its own context, i.e. its own cache — the `Carrier.NODE` case |
| `dependency_injector` (Python) | `singleton`, `factory`, `resource` | `providers.Scope` declared with `scope=` and opened as a context manager, arbitrarily nested | Closest prior art for the *tree* half: nesting is an explicit context, levels are declared per provider |
| `injector` (Python) | `singleton`, `threadlocal`, `noprovider` | `@inject` + `scope=` decorator on a class | Shows that a per-provider decorator without an order cannot express narrowing |
| `lauren` framework | `Scope.TRANSIENT`/`REQUEST`/`SINGLETON` (the reference) | none | The parity baseline: PRD 08 §5.x records it, and PRD 15 §1.6 already found nesting absent there |

Two conclusions carry into §5: the **ladder is per container** (Spring, Guice),
and a level is a **cache plus a rule for which node owns it** (Spring's
`Scope.get`, CDI's `Context`). Neither is expressible with the current
`IntEnum` alone.

---

## 5. Proposed API

### 5.1 The protocol and the objects

```python fragment
from __future__ import annotations

import enum
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Protocol, runtime_checkable


class Carrier(enum.Enum):
    """Where an instance of this scope is stored."""

    CONTAINER = "container"  # one per DIContainer, torn down by shutdown()
    NODE = "node"            # one per open scope node of this level
    NONE = "none"            # never cached, never torn down


@runtime_checkable
class ScopeLike(Protocol):
    """The whole contract a scope must satisfy. Three read-only attributes."""

    @property
    def name(self) -> str: ...

    @property
    def rank(self) -> int: ...

    @property
    def carrier(self) -> Carrier: ...


@dataclass(frozen=True, slots=True)
class ScopeDef:
    """The ready-made ScopeLike: a name, a rank, and the carrier that owns it."""

    name: str
    rank: int
    carrier: Carrier

    def __str__(self) -> str:
        """The name, never enum formatting: messages must be version-stable."""
        return self.name


class ScopeSet:
    """An ordered, validated, frozen ladder of ScopeLike levels, narrowest first."""

    def __init__(
        self,
        *levels: ScopeLike | ScopeSet,
        default: ScopeLike | str | None = None,
        aliases: Mapping[object, ScopeLike | str] | None = None,
    ) -> None:
        ...

    @classmethod
    def from_enum(
        cls,
        enum_type: type[enum.Enum],
        carriers: Mapping[str, Carrier] | Callable[[enum.Enum], Carrier],
        *,
        default: str | None = None,
    ) -> ScopeSet:
        ...
```

**`ScopeLike` is the contract; `ScopeDef` is a convenience.** Nothing in the
library tests `isinstance(x, ScopeDef)`: a level is whatever a ladder holds, and
the ladder canonicalises what it is given (§5.4). A downstream may therefore use
a frozen dataclass of its own, a `NamedTuple`, or an `IntEnum` that grew the
three attributes, and the container does not care which. `rank` is an `int`;
`name` is a non-empty `str` unique within the ladder; `carrier` is a `Carrier`.

**Rank rises with lifetime.** The narrowest level has the lowest rank, the widest
the highest — the direction the built-ins already have (`TRANSIENT = 0` <
`REQUEST = 1` < `SINGLETON = 2`) and the one PRD 03 §5.2's rule needs: a consumer
may not outlive its dependency, i.e. `consumer.rank <= dependency.rank`. A
ladder is *narrowest first*. Ranks need only be unique and orderable; they are
**not** required to be contiguous or to start at 0 (§5.8 states the one reason
the first draft wanted that and why a carrier makes it unnecessary).

`ScopeDef` is a value object, so it is hashable, comparable, printable and
serialisable without an `Enum` metaclass in the way.

As built, `ScopeSet` also exposes what the container reads: `levels`, `names`,
`default`, `default_node` (the narrowest `Carrier.NODE` level, or `None`),
`container_level` (the widest `Carrier.CONTAINER` level, where a registered value
lives), `lookup(x)` (a level or `None`) and `resolve(x)` (a level or
`unknown_scope`). A ladder must hold **at least one `Carrier.CONTAINER` level**,
otherwise `invalid_ladder`: a container with nowhere to keep a value, a registered
instance or a `startup()` singleton cannot honour `register_value`. Levels are held
sorted by rank whatever order they were given, and every level must be hashable.

### 5.2 `Scope` stays an `IntEnum` and becomes the default ladder

`Scope` is **not** turned into an enum of `ScopeDef` values. It stays the
`IntEnum` it is, so every existing spelling keeps its meaning, and it gains the
three `ScopeLike` attributes as properties derived from one private table:

```python fragment
import enum

from lauren_di import Carrier


class Scope(enum.IntEnum):
    """The default ladder: three levels, the ranks and names unchanged."""

    TRANSIENT = 0
    REQUEST = 1
    SINGLETON = 2

    @property
    def rank(self) -> int:
        return int(self)

    @property
    def carrier(self) -> Carrier:
        return _CARRIERS[self]

    # `name` is Enum's own attribute; `str(scope)` is pinned to the lower-case
    # name by PRD 03 §5.1, so a message never renders `Scope.REQUEST`.


_CARRIERS = {
    Scope.TRANSIENT: Carrier.NONE,
    Scope.REQUEST: Carrier.NODE,
    Scope.SINGLETON: Carrier.CONTAINER,
}
```

As built, `Scope.name` is **overridden** to return the lower-case name
(`Scope.REQUEST.name == "request"`), because the protocol's `name` is the name the
ladder, `level=` and every message use, and the enum's own upper-case `name` would
have made `DEFAULT_LADDER["request"]` and a message disagree. The member map
(`Scope["REQUEST"]`), `repr` and `_name_` are unchanged. `DEFAULT_LADDER` lives in
`lauren_di.types` and is not in `lauren_di.__all__`, so the public surface grows by
exactly four names (`Carrier`, `ScopeLike`, `ScopeDef`, `ScopeSet`), as §6.1 and
PRD 01 §5.3 say.

| Claim | Preserved because |
|---|---|
| `@injectable(scope=Scope.REQUEST)` unchanged at every call site | the member object is still `Scope.REQUEST`; nothing is wrapped |
| `TRANSIENT = 0`, `REQUEST = 1`, `SINGLETON = 2` | still an `IntEnum`; `Scope.REQUEST == 1` stays true, and so do JSON round-tripping and `sorted()` |
| `Scope.TRANSIENT < Scope.REQUEST < Scope.SINGLETON` | integer ordering, unchanged |
| `str(scope)`, `label` | `str()` is the lower-case name (PRD 03 §5.1); `label` stays as a deprecated alias of `name` (§5.9) |
| the default container | `DIContainer()` and `DIContainer(scopes=ScopeSet(Scope.TRANSIENT, Scope.REQUEST, Scope.SINGLETON))` are the same container (the ladder `Scope` builds is exposed as `DEFAULT_LADDER`) |

The first draft made `Scope` a plain `Enum` of `ScopeDef` values. That broke
`== 1`, arithmetic, JSON and `IntEnum` interop for no benefit: the protocol is
structural, so `Scope` satisfies it by *having* the attributes, not by changing
what it is. The case where an `IntEnum` member is **not** itself a `ScopeLike` —
a downstream enum that has no `carrier` — is §5.3's `from_enum`.

`@injectable(scope=Scope.REQUEST)` therefore compiles to exactly today's
behaviour, and `carrier` is read from the level rather than inferred from
membership in the enum.

### 5.3 A downstream ladder

```python fragment
from lauren_di import Carrier, DIContainer, ScopeDef, ScopeSet, injectable

AppScopes = ScopeSet(
    ScopeDef("transient", 0, Carrier.NONE),           # narrowest: never cached
    ScopeDef("transaction", 1, Carrier.NODE),         # one per transaction node
    ScopeDef("job", 2, Carrier.NODE),                 # one per job node
    ScopeDef("request", 3, Carrier.NODE),             # one per request node
    ScopeDef("app", 4, Carrier.CONTAINER),            # widest: one per container
)

container = DIContainer(scopes=AppScopes)


@injectable(scope=AppScopes["job"])
class UnitOfWork:
    ...
```

Rank rises with lifetime, so `app` (4) is the widest and a `job` provider
(2) may depend on a `request` provider (3) but not the reverse. A reader who
lists a ladder in lifetime order — `global > app > request > job > transaction`
— reads it right to left in `ScopeSet(...)`, which is narrowest first.

Notes that the specification fixes:

* `ScopeSet.__getitem__` accepts the name (above), a level, or any alias the
  ladder holds, and raises `KeyError` with the known names in the message;
* a ladder may include members of the default ladder (`Scope.TRANSIENT`), which
  is the migration path for an app that only needs *more* levels; a `ScopeSet`
  may be passed where levels are expected to extend it
  (`ScopeSet(DEFAULT_LADDER, ScopeDef("job", 1, Carrier.NODE))` fails
  `invalid_ladder` on the duplicate rank and says so, so the extension is
  explicit about where the new level sits);
* two ladders in one container is a construction error (`invalid_ladder`), so
  there is exactly one ordering the compiler can trust;
* `DIContainer(scopes=None)` is the default ladder, i.e. today;
* `ScopeSet(..., default=...)` names the level a bare `register(X)` gets. When
  omitted it is the widest `Carrier.CONTAINER` level, which is `singleton` on the
  default ladder and so preserves today's `register()` default.

#### Bring your own type — `from_enum`

An application that already has a scope enum does not rewrite it:

```python fragment
import enum

from lauren_di import Carrier, DIContainer, ScopeSet, injectable


class Lifetime(enum.IntEnum):          # the application's own type, unchanged
    ONCE = 10
    JOB = 20
    REQUEST = 30
    APP = 40


Ladder = ScopeSet.from_enum(
    Lifetime,
    carriers={
        "ONCE": Carrier.NONE,
        "JOB": Carrier.NODE,
        "REQUEST": Carrier.NODE,
        "APP": Carrier.CONTAINER,
    },
)


@injectable(scope=Lifetime.JOB)         # the downstream member, used directly
class UnitOfWork:
    ...


container = DIContainer(scopes=Ladder)
```

`from_enum` reads `int(member)` (or an integer `.value`, or definition order for
a non-integer enum) as the rank and `member.name.lower()` as the level name, takes
the carrier from the mapping or the callable, and records each enum member as an
**alias** of the level it produced. The ranks are the application's own (10, 20,
30, 40: sparse, with room to insert), and nothing here imports `Scope`.

### 5.4 Providers and the ladder

The decorator never validates a scope; **the ladder does**. `@injectable(scope=X)`
stores `X` unexamined, because at decoration time no container (and so no ladder)
exists, and that is what lets a library decorate with a scope type the
application has never heard of (§5.12). `register()` then *canonicalises*: it
resolves `X` against the container's ladder and stores the ladder's own level in
`Provider.scope`. Everything downstream (compile, cache, teardown, messages) sees
only canonical levels.

Resolution of a scope value `X` against a ladder, in order:

1. `X` is a level of the ladder (identity or equal `(name, rank, carrier)`, **of the
   same type**: lookups are keyed on `(type(X), X)`, so a foreign `IntEnum` member
   whose value equals `Scope.SINGLETON` is not that scope, which is the §1.2
   coincidence);
2. `X` is a key of the ladder's `aliases` (including the members `from_enum`
   registered; keyed by type and value as in step 1);
3. `X` is a level *name* (a `str`), or a `ScopeLike` whose `(name, rank)` equals a
   level's, so serialised configuration round-trips;
4. otherwise `LifecycleConfigError(reason="unknown_scope")`, with the ladder's
   names in `detail["known"]`.
   The message is written to be acted on: a foreign enum member renders as `Type.MEMBER` (two libraries may
   both have a `CONNECTION`) and is followed by the `aliases={Type.MEMBER: '<level>'}` that would map it; a
   mistyped level name gets `did you mean 'request'?` instead.

| Surface | Today | After |
|---|---|---|
| `@injectable(scope=)` | `Scope` | anything; resolved by the ladder at `register()` |
| `register(..., scope=)` | `Scope` | anything the ladder resolves; omitted means the ladder's `default` |
| `register_custom(..., scope=)` | `Scope`, not `TRANSIENT` | any level whose `tracked` is `False` is refused, not just `TRANSIENT` |
| `ProviderOverride(scope=)` | may widen only (D-44) | rank comparison within one ladder, unchanged rule |
| `Provider.scope` | `Scope` | `ScopeLike`, always a canonical level of the container's ladder |
| `strict_request_scope=True` | `Scope.REQUEST` | the ladder's narrowest `Carrier.NODE` level (`request` on the default ladder), see §5.9 |
| `value_tokens=` seeding | `row.scope is Scope.SINGLETON` | `row.scope.carrier is Carrier.CONTAINER` |

`tracked` is a library-side helper, `carrier is not Carrier.NONE`, computed from
the protocol rather than demanded of it: the *contract* stays three attributes.
As built, the `scope=` parameters are annotated `ScopeLike | enum.Enum | None`: an enum member
is what `from_enum` and `aliases=` map (§5.3, §5.12), so a library's `@injectable(scope=DbScope.CONNECTION)`
stays type-correct, while an object with `name` and `rank` but no `carrier` (T16-33) is still rejected.
An *omitted* scope is not the same as an explicit `Scope.SINGLETON`: `InjectableMeta`
and `CustomProvider` carry `scope_defaulted`, set when the decorator or helper was
called without `scope=`, so `@injectable()` means "the ladder's default" on every
ladder while `@injectable(scope=Scope.SINGLETON)` on a ladder that lacks it is
`unknown_scope`. The decorator's default value is still `Scope.SINGLETON`
(`injectable_meta(X).scope is Scope.SINGLETON`), which is what PRD 02 pins.

### 5.5 Carriers and runtime dispatch

`_instantiate` (`_container.py:2023` lookup, `:2114` store) is re-expressed as
three carrier cases, and they are the *same* three behaviours the library has
today:

| Carrier | Read from | Written to | Torn down by |
|---|---|---|---|
| `CONTAINER` | the container's singleton map | same | `container.shutdown()` (PRD 03 §5.6) |
| `NODE` | the open scope's cache, read-through to ancestors (PRD 15 §5.3) | §5.7 | the node's `close()` (PRD 15 §5.4) |
| `NONE` | nothing | nothing | never; a generator provider is refused at registration (PRD 03 §5.7) |

Identity checks disappear: `is Scope.SINGLETON` at `_container.py:654` and
`:1366` becomes `carrier is Carrier.CONTAINER`, and a custom `CONTAINER` level
therefore behaves like a second singleton tier *per ladder*, which is what
`app` means in §5.3.

### 5.6 The scope tree names its levels

```python fragment
async with container.scope(level="request") as request:
    async with request.scope(level="job", values={"job_id": 7}) as job:
        async with job.scope(level="transaction") as tx:
            uow = await job.resolve(UnitOfWork)      # cached at the job node
```

| Rule | Statement |
|---|---|
| Name | `level=` accepts a ladder name, a level, or an alias, and must resolve to a `Carrier.NODE` level; a `CONTAINER` or `NONE` level raises `LifecycleConfigError(reason="level_not_node")`, because no node can own it (the container owns `app`) |
| Omitted, at a root | the ladder's narrowest `Carrier.NODE` level, which is `request` on the default ladder, as today |
| Omitted, at a child | **the parent's own level.** `scoped.scope().scope()` keeps opening same-level sub-units to any depth, which is PRD 15's contract and is unchanged |
| Order | an explicit `level=` must have a rank **strictly lower** than its parent's (a child is narrower than its parent), else `LifecycleConfigError(reason="level_order")` at open, before anything is constructed. Equal rank is "omitted", not an explicit level |
| Introspection | `ResolutionScope.level` returns the node's level; `depth` (PRD 15 §5.2) stays the raw count |
| Backstop | `max_scope_depth` (D-67) is unchanged and now secondary: it catches a *valid* order repeated too deep, which the ladder cannot |

The first draft said "a child's rank must be greater than its parent's", which
was wrong twice: the direction (rank rises with lifetime) and the default case
(an unnamed child of a `request` node is a `request` node, so a strict check
would have rejected PRD 15's own nesting). A ladder lets a host assert its
structure: a `request` opened under a `job` fails at open, not as a guessed
integer.

### 5.7 Which level caches a new instance — one rule, open for review

A `Carrier.NODE` instance has to be stored in *some* node's cache. Two readings
were defensible and the first draft carried both, recommending different ones for
different ladders. Revision 2 reduces that to one rule, because it turned out the
two readings **coincide on every ladder with a single `NODE` level**, which
includes the default one.

**Reading A — cache at the node that asked** (today: PRD 15 §5.3, D-65).

```
root(1) -> child(2) -> inner(3); a REQUEST object first touched at inner:
after inner closed:  state == 'destroyed'
root then resolves:  s2 is not s   -> 2 sessions created in one request
parent-first: same object? True
child-first:  same object? False
```

Simple, but **lifetime depends on resolution order**: an object declared at one
level can die with a narrower sub-scope while the unit that declared it is still
running.

**Reading B — cache at the nearest ancestor-or-self whose level is the level the
provider declares.**

```
request(root) -> job -> transaction; a "request"-level object first touched at transaction:
  -> the nearest ancestor-or-self at level "request" caches it (root)
  -> transaction, job and root resolve the identical instance; close(transaction) tears down nothing
a "job"-level object touched at root:  -> LifecycleViolationError(reason="level_not_open")
```

**The rule (proposed): Reading B.** On a ladder with one `NODE` level, "the
nearest ancestor-or-self at the provider's level" *is* the asking node, because
an unnamed child inherits its parent's level (§5.6); B therefore reproduces A, and
PRD 15's behaviour is unchanged (`T16-04`, `T16-19`). Where a ladder has several
`NODE` levels B gives the declaration the ownership A cannot, and a user who wants
a per-sub-unit instance declares a level for it (`job`, `transaction`) rather than
relying on where resolution happened to start.

Costs, stated so review can weigh them: the write target is no longer
`request_cache` (the scope hands `_instantiate` the owning node); a token first
requested below its level walks upward (measured flat to depth 1,000, §6.7);
resolving a provider whose level is not open in the chain is an explicit error,
`level_not_open`, not an uncached transient. D-77 stays **open for review**; both
programs are pinned (`T16-19`, `T16-20`) so switching is a test diff, not a
redesign.

### 5.8 Validation and errors

| Check | When | Error | `detail` |
|---|---|---|---|
| every level satisfies `ScopeLike`; names unique and non-empty; ranks unique ints; carriers are `Carrier`; `default` and every alias target is a level | `ScopeSet(...)` / `DIContainer(scopes=...)` | `LifecycleConfigError` | `reason: "invalid_ladder"`, `ranks`, `names` |
| scope not in this container's ladder | registration | `LifecycleConfigError` | `reason: "unknown_scope"`, `scope`, `known` |
| consumer outlives dependency | `compile()` (PRD 05 §5.2 phase 3) | `DIScopeViolationError` | `dependent_scope`, `dependency_scope` (names, not `Scope.label`) |
| override widens the target | registration | `LifecycleConfigError` | `reason: "scope_widen"` |
| child level not narrower than parent | `scope(level=...)` | `LifecycleConfigError` | `reason: "level_order"`, `parent_level`, `level` |
| `level=` names a `CONTAINER` or `NONE` level | `scope(level=...)` | `LifecycleConfigError` | `reason: "level_not_node"`, `level`, `carrier` |
| provider's level is not open in the chain | resolve | `LifecycleViolationError` | `reason: "level_not_open"`, `provider_level`, `open_levels` |
| supplied generator for an untracked scope | registration | `LifecycleConfigError` | existing reasons, now `tracked`-based |

The first draft required the ladder to be contiguous from 0 with an uncached rank 0,
to keep a rank from falling into a hole (§1.2). A carrier makes that unnecessary:
dispatch is on the declared `carrier` of a canonical level, never on a rank range,
so sparse ranks (10, 20, 30) and a ladder with no uncached level are valid, and
any number of `CONTAINER` levels may coexist (the first draft's "at most one"
contradicted §5.5 and §6.7). Container-carried instances are torn down by
`shutdown()` in reverse creation order, as today (PRD 03 §5.6).

Every scope rendered in a message goes through the protocol's `name`, so §1.4's
`AttributeError` cannot occur: there is no table to miss a key.

### 5.9 Deprecations and migration

Deprecations are allowed if they buy a cleaner abstraction (the review decision),
and three are worth taking:

| Change | Deprecated | Removed | Migration |
|---|---|---|---|
| `Scope.label` | yes — `ScopeDef.name` is the protocol | next major | `str(scope)` and `scope.name` already agree |
| `max_scope_depth` as *the* way to bound nesting | yes — `level=` + ladder order is the primary | not removed (D-67 rate-limits a real hazard) | keep the cap, add the ladder |
| reading a scope with `is Scope.X` in user code | yes — `carrier` is the predicate | next major | `scope.carrier is Carrier.CONTAINER` |

`strict_request_scope` keeps its name and its meaning: resolving a provider whose
level is node-carried outside any open scope is an error. As built it applies to
**every `Carrier.NODE` level**, not only the narrowest (the first draft's wording): a
provider declared at `job` resolved with no scope open degrades to an untracked
transient exactly as a `request` one does, so excusing it would leave the leak this
flag exists to close. The error's `detail["level"]` names the provider's own level, and
on the default ladder (one node level) the behaviour is unchanged. Documented in
`docs/guides/scopes.md`.

`Scope.label` is deprecated **without a runtime `DeprecationWarning`**: this section
says "deprecated alias of `name`", the existing suite and the executed reference
examples call it, and a warning would turn every such call into noise for no
migration benefit. It is documented as deprecated in the changelog, the reference
and the scopes guide, and removed in the next major.

### 5.10 A complete program

```python fragment
import asyncio

from lauren_di import Carrier, DIContainer, ScopeDef, ScopeSet, injectable, pre_destruct

AppScopes = ScopeSet(
    ScopeDef("transient", 0, Carrier.NONE),
    ScopeDef("job", 1, Carrier.NODE),
    ScopeDef("request", 2, Carrier.NODE),
    ScopeDef("app", 3, Carrier.CONTAINER),
)


@injectable(scope=AppScopes["app"])
class Settings:
    pass


@injectable(scope=AppScopes["request"])
class Session:
    pass


@injectable(scope=AppScopes["job"])
class UnitOfWork:
    def __init__(self, session: Session) -> None:
        self.session = session

    @pre_destruct
    def close(self) -> None:
        ...


async def main() -> None:
    container = DIContainer(scopes=AppScopes)
    container.register(Settings)
    container.register(Session)
    container.register(UnitOfWork)
    async with container.scope(level="request") as request:
        session = await request.resolve(Session)
        async with request.scope(level="job") as job:
            uow = await job.resolve(UnitOfWork)
            assert uow.session is session          # owned by the request node (§5.7)
        assert request.level.name == "request"
        assert AppScopes["job"].rank < request.level.rank   # narrower child


asyncio.run(main())
```

### 5.11 The independence rule

The objective ("no downstream is constrained by `Scope`") is a property of the
code, so it is stated as one the repository can check:

1. **One reader.** Outside `types.py`, no module in `lauren_di` names `Scope`
   (the package's own `from .types import Scope` re-export aside). The one allowed
   expression that builds the default ladder is `DEFAULT_LADDER` in `types.py`, so
   the allowance is unused: every other site reads `.name`, `.rank` or `.carrier` of
   a canonical level. `T16-27` parses the package and fails on any other `Scope`
   reference, so the rule cannot rot.
2. **No `isinstance` on a scope.** Neither `Scope` nor `ScopeDef` is tested with
   `isinstance` anywhere in the package; membership is `in ladder`.
3. **One ladder at a time.** A container's ladder is chosen at construction; no
   code path consults a module-global, a default registry or `Scope` for a
   decision a ladder can make.
4. **The conformance suite.** Behaviour tests are written once against a
   `ladder` fixture and run under three ladders (`T16-25`): the default ladder; a
   four-level `ScopeDef` ladder whose names are *not* `request`/`singleton`; and
   a ladder built by `from_enum` over an enum with sparse ranks that never imports
   `Scope`. A behaviour that holds only on the default ladder is, by definition, a
   constraint `Scope` imposes, and fails here.
5. **Host adapters take a level, not a name.** PRD 09's adapters open
   `container.scope(level=<configured>)`, where the configured level defaults to
   the ladder's `default_node`; none says `"request"` (`T16-35`). In
   `examples/apps/_host.py` the single place that opens a scope is
   `HostUnit.open()`, which reads its `level=` argument or `LAUREN_DI_UNIT_LEVEL`;
   the sixteen adapters all go through it.

### 5.12 A library that does not know the application's ladder

A library ships providers; an application owns the ladder. Without this section
the library must pick `Scope`, and the application inherits a three-level
vocabulary it did not choose.

```python fragment
import enum

from lauren_di import Carrier, DIContainer, ScopeDef, ScopeSet, injectable


class DbScope(enum.Enum):               # the library's own scope type
    CONNECTION = "connection"
    STATEMENT = "statement"


@injectable(scope=DbScope.CONNECTION)   # the library never imports lauren_di's Scope
class ConnectionPool:
    ...


AppScopes = ScopeSet(
    ScopeDef("transient", 0, Carrier.NONE),
    ScopeDef("request", 1, Carrier.NODE),
    ScopeDef("app", 2, Carrier.CONTAINER),
    aliases={
        DbScope.CONNECTION: "request",   # the application decides what the
        DbScope.STATEMENT: "transient",  # library's lifetimes mean here
    },
)

container = DIContainer(scopes=AppScopes)
container.register(ConnectionPool)       # canonicalised to the `request` level
```

An unmapped foreign scope is `unknown_scope` at registration, naming the aliases
the ladder does hold, so a library that adds a scope in a minor release fails
loudly at the application's startup, not as a silent leak. Two libraries with two
scope types coexist because aliases are per ladder, and an alias key may be any
hashable object, so equality — not a shared base class — is the bridge.

---

## 6. Architecture Fit & Feasibility

### 6.1 Where the change lives

| File | Sites | Change |
|---|---|---|
| `lauren_di/types.py` | `Scope` (all of it) | `Carrier`, `ScopeDef`, `ScopeSet`, `Scope` re-expressed; `label` deprecated; imports only `_errors` (for `invalid_ladder` / `unknown_scope`) |
| `lauren_di/_container.py` | 32 of the 36 | carriers replace identity; ladder validation at registration; level-order at `scope()`; messages render `name` |
| `lauren_di/_custom.py` | 4 (`:238`, `:337`, `:378`, `:410`) | `Provider.scope: ScopeDef`; the `TRANSIENT` refusal becomes `tracked` |
| `lauren_di/_scope.py` | 0 directly | gains `level`, the order check, and (Reading B) a write target |
| `lauren_di/__init__.py` | exports | `Carrier`, `ScopeDef`, `ScopeSet` added to `__all__` |

No new module is needed: the protocol belongs in `types.py`, which PRD 03 §6.5
already designates as the "data only, no container import" layer, and which the
import graph therefore allows `_container` and `_scope` to read.

### 6.2 The 36 sites by role

| Role | Count | Sites | Replacement |
|---|---|---|---|
| default value `scope=Scope.SINGLETON` | 8 | `_container.py:216,670,891,955`, `_custom.py:238,337,378`, `_container.py:807` | `scopes.singleton` (the ladder's own member) |
| identity predicate | 4 | `:654`, `:1366`, `:2023`, `:2114` | `carrier is Carrier.*` |
| ordering comparison | 2 | `:602`, `:1513` | unchanged (`rank`), messages via `name` |
| request-specific runtime | 3 | `:2027`, `:2116`, `:2134` | `carrier is Carrier.NODE` |
| `TRANSIENT` guard | 2 | `:461`, `:985` | `not scope.tracked` |
| placeholder/stamp | 4 | `:442`, `:851`, `:1042`, `:1075` | unchanged, typed `ScopeDef` |
| message rendering (`label`) | 5 | `:609`, `:1519`, `:1520`, `:1526`, `:1527` | `scope.name` |
| import/annotation/`__all__` | 8 | `types.py:17,48,56`, imports | `ScopeDef` alias export |

`grep -c "Scope\." lauren_di/*.py` is 36, and this table accounts for all of
them, so a reviewer can diff the migration mechanically.

### 6.3 Why a value object, not an enum

Three measured facts decide it. First, §1.1: the enum cannot be subclassed, so
"just add a member" is not an option — the extension point must be a *new object
type*. Second, §1.2: an unrelated `IntEnum` is already accepted today and
silently degrades to a leaking transient, so the library cannot distinguish a
foreign scope from a ladder member without a protocol to check membership
against. Third, §1.4: `label` is a closed table keyed by the built-in members, so
every new scope needs a parallel hand-written table somewhere.

`ScopeDef` answers all three: membership is `in ladder`, the carrier is declared
rather than inferred, and `name` cannot be missing. Keeping `Scope` an `IntEnum`
that *satisfies* the protocol by gaining three properties means those answers
arrive with no migration for existing users (G2), which is the only reason this
package can change the scope model this much without a major version.

### 6.4 Alternatives weighed

| # | Alternative | Why not |
|---|---|---|
| 1 | Subclass `Scope` in the user's code | Impossible: `TypeError: cannot extend <enum 'Scope'>` (§1.1) |
| 2 | Accept any `IntEnum` whose ints happen to line up | Today's silent leak (§1.2): no teardown, no error, no way to check membership |
| 3 | A ladder of plain `str` names, no ranks | Rank is what makes the narrowing rule `compile()` already uses (PRD 03 §5.2) expressible; names alone cannot order an edge |
| 4 | Keep three ranks and let apps map `app`→`SINGLETON` | The mapping is invisible in the declaration and cannot express two `NODE` levels (`job` under `request`) |
| 5 | Register scopes globally (module-level registry) | Two libraries in one process would share an ordering neither controls; Spring's per-factory registry is the proven shape (§4) |
| 6 | Per-provider `level=` keyword | Refused as D-69 and still right: `compile()` reads declarations, and a call-site lifetime is unvalidatable |
| 7 | A `Carrier` that is a callable (user-owned cache factory) | Open-ended: teardown ordering (PRD 03 §5.7) would become user code, and no test could pin it. Three carriers cover the measured needs |
| 9 | A nominal base class (`class ScopeBase(ABC)`) every scope must inherit | Inheritance *is* the constraint this page removes: a library's enum could not be a scope without importing lauren-di and changing its bases. A structural `Protocol` (§5.1) asks for three attributes and nothing else |
| 10 | Make `DIContainer` generic over the scope type (`DIContainer[S]`) | The type parameter would leak into every provider, override, scope and adapter signature, and a ladder is validated at runtime anyway; `ScopeLike` plus a runtime ladder gives the same safety without the parameter |
| 11 | Require ranks to be contiguous and rank 0 uncached | Constrains a downstream's own numbering (10/20/30) and its need for a terminal uncached level; dispatch on `carrier` removes the hole this was guarding (§5.8) |
| 8 | Reading B for every ladder, including the default | Superseded: Revision 2 shows B reproduces A on a one-`NODE`-level ladder (§5.7), so one rule serves every ladder and the two-regime recommendation is dropped |

### 6.5 Evidence index

| Claim | Asserted by |
|---|---|
| the enum cannot be extended | §1.1 transcript, re-run by `T16-01` on the shipped `Scope` |
| a foreign scope compiles and is never cached or torn down | §1.2 transcript, `T16-11`, `T16-12` |
| the narrowing rule reads a foreign rank as "wider than everything" | §1.3 transcript, `T16-12` |
| a foreign scope raises `AttributeError` from the error path | §1.4 transcript, `T16-17` |
| order decides a `REQUEST` instance's lifetime | §1.7 and §5.7 transcripts (`T16-19`, `T16-20`) |
| `Scope` as 0/1/2 is unchanged | `T16-03`, `T16-04`, and `prds/check_consistency.py`'s `symbols` check |
| the 36 sites and their roles | §6.2 table, re-derivable with `grep -c "Scope\." lauren_di/*.py` |
| the default ladder behaves exactly as today | the existing suite: `tests/integration/test_nested_scopes.py` and `tests/unit/test_scope_cache.py` must pass unmodified |

### 6.6 Measurements

Recorded on CPython 3.13.13 against `6869291`, one registration per case, each
number reproduced at least twice:

| Observation | Measured |
|---|---|
| `class AppScope(Scope)` | `TypeError: <enum 'AppScope'> cannot extend <enum 'Scope'>` |
| `compile()` with `scope=AppScope.APP` | accepted, no error |
| two resolves in one scope, `AppScope.APP` | 2 constructs, distinct instances |
| `@pre_destruct` on the same provider | never runs (0 teardowns, 4 constructs) |
| `scope=AppScope.JOB` depending on `Scope.REQUEST` | `builtins.AttributeError: 'AppScope' object has no attribute 'label'` |
| `Scope.` references in `lauren_di/*.py` | 36 |
| a `REQUEST` instance first touched at depth 3 | destroyed when depth 3 closes; the root builds a second |
| coverage gate / current figure | `fail_under = 85.0` / 89.12 % branch |

### 6.7 Risks and limits

1. **A ladder is a container-wide policy, so a second container needs a second
   ladder.** Two libraries in one process cannot share levels, by design (§3.5).
   Mitigation: `ScopeSet` is a value object, so a shared definition can be
   constructed once and passed to both containers; only the *instances* are
   per-container.
2. **A custom `Carrier.CONTAINER` level is not `SINGLETON`.** A custom `app` level and
   `singleton` both live in container-owned storage, so a graph that mixes them
   has two container-wide tiers whose teardown is one `shutdown()`. Stated
   because "container carrier" suggests one tier; §5.5's table is the contract.
3. **Reading B costs an upward search on a miss.** A `request`-tier token first
   requested at depth 3 walks three nodes. Measured cost of the equivalent walk
   today is flat to depth 1,000 (PRD 15 §6.6, ~3.3 µs per cache-hit resolve), so
   this is accepted; a future memo must preserve "the declared level owns it".
4. **Deprecating `is Scope.X` in user code cannot be automated.** A user who
   compares identity keeps working for the default ladder (§5.2 keeps the
   objects) but gets no warning until the major. Mitigation: the migration table
   is in §5.9 and `docs/guides/scopes.md`'s "custom levels" section repeats it.
5. **`level=` is a string, so a typo is a runtime error.** Mitigation: accepted
   eagerly at `scope()` with the known names in `detail`, and `ScopeSet.__getitem__`
   is the spelling examples use.
6. **This page does not settle §5.7.** D-77 is registered as open for review on
   purpose: the recommendation (B for declared ladders, A for the default) is a
   judgement about which failure is worse, and it changes what "a sub-unit with
   its own transaction" compiles to.

---

## 7. Error Catalog Impact

| Error | Change | `reason` / `detail` |
|---|---|---|
| `LifecycleConfigError` | **new reasons** | `invalid_ladder` (`ranks`, `names`); `unknown_scope` (`scope`, `known`); `level_order` (`parent_level`, `level`) |
| `LifecycleConfigError` | **widened rule** | the generator-for-untracked-scope refusal is `not scope.tracked`, so a custom uncached level is refused like `TRANSIENT` |
| `DIScopeViolationError` | **message/detail only** | `dependent_scope` and `dependency_scope` are ladder **names**; the `AttributeError` of §1.4 becomes this error |
| `LifecycleViolationError` | unchanged | `depth_exceeded` still comes from `max_scope_depth` (D-67) |
| `DestructError` | unchanged | a custom `NODE` level's failures are reported by the node that created the instance (PRD 15 §5.4) |
| `OverrideError` / `scope_widen` | unchanged rule, ladder-local rank | `hint` renders `name` instead of `label` |

PRD 05 §5.6's catalogue gains three `reason` values and two `detail` fields; no
root-level exception is added or removed.

---

## 8. Phased Implementation Plan

| Phase | Work | Gate |
|---|---|---|
| 0 | The conformance fixture (`ladder` × 3) and the `Scope`-reference gate, both written **first** and red where they must be | `T16-25`, `T16-27` collect and fail for the right reason |
| 1 | `Carrier`, `ScopeLike`, `ScopeDef`, `ScopeSet` (+ `from_enum`, `aliases`, `default`) in `types.py`; `Scope` gains `rank` / `carrier`, `label` kept; `__all__` exports | `T16-01` … `T16-04`, `T16-26`, `T16-28` … `T16-34`; the existing suite unmodified |
| 2 | Carrier dispatch replaces the four identity predicates and the two `TRANSIENT` guards; `Provider.scope: ScopeDef` through `_custom.py` | `T16-09`, `T16-10`; `nox -s typecheck` |
| 3 | Ladder validation at construction and registration (`invalid_ladder`, `unknown_scope`); the §1.2 leak becomes an error | `T16-11`, `T16-12` |
| 4 | `level=` on `container.scope()` and `ResolutionScope.scope()`, `ResolutionScope.level`, level-order check; `max_scope_depth` documented as backstop | `T16-13` … `T16-16` |
| 5 | Message/detail rendering through `name`; deprecation shims and the §5.9 table | `T16-17`, `T16-18`; `nox -s prds` |
| 6 | Whichever §5.7 answer the reviewer picks, with its tests | `T16-19`, `T16-20` |
| 7 | Sweep: every remaining `Scope` reference outside `types.py` and the default-ladder expression is replaced; host adapters take `level=` | `T16-27`, `T16-35`; the conformance suite is green on all three ladders |

Each phase is independently revertible: phases 1–2 are behaviour-preserving,
phase 3 is the only one that can reject a graph that compiles today, and phases
4–6 add surface.

---

## 9. Documentation & Convention Updates

1. `docs/guides/scopes.md` gains a **"Custom levels"** section: the `ScopeSet`
   example from §5.3, the level tree from §5.6, and the §5.9 migration table.
2. A **"Bring your own scope"** page under `docs/guides/` covers §5.3 (`from_enum`), §5.11 and §5.12 (a library's own scope type and `aliases=`), with every example executed.
   `docs/reference.md` documents `Carrier`, `ScopeLike`, `ScopeDef`, `ScopeSet` and the
   `scope(level=...)` / `ResolutionScope.level` members.
3. `docs/api/` (mkdocs) gains the three new symbols; the nav is unchanged
   because they live on existing pages.
4. `README.md`'s feature list names extensible scopes without promising a fourth
   built-in tier.
5. `llms-full.txt` / `llms.txt` regenerate through the existing `llms_check`
   corpus gate, which already covers `docs/**` and the CHANGELOG.
6. `CHANGELOG.md` gets an **Added** entry for the protocol, a **Changed** entry
   for `Provider.scope`'s type and the `unknown_scope` rejection, and a
   **Deprecated** entry for `Scope.label` — all under `[Unreleased]`.
7. PRD 03 §5.1 and §5.2 cite this page for the protocol; PRD 05 §5.6 and §7 cite
   the three new `reason` values; PRD 15 §5.3 records which §5.7 answer the
   reviewer chose once D-77 closes; PRD 09 §5.2 names `level=` as how a host
   declares the level it opens.
8. The decision register in `prds/README.md` §4 gains D-71 … D-78 with this page
   in the PRD column, and the index in §2 gains the row for 16.

---

## 10. Test Plan

### 10.1 Enumerated test cases

| ID | Case | Asserts |
|---|---|---|
| T16-01 | ladder construction | a set with unique names and unique int ranks builds, **including sparse ranks and no uncached level**; a duplicate name, a duplicate rank, a non-`ScopeLike` member or a dangling `default`/alias target raises `invalid_ladder`; two `CONTAINER` levels are accepted |
| T16-02 | ladder lookup | `ScopeSet["job"]` and `ScopeSet[def]` return the same object; an unknown name raises `KeyError` naming the known levels |
| T16-03 | `Scope` is the default ladder | members are `ScopeDef`s, `TRANSIENT < REQUEST < SINGLETON`, and `TRANSIENT = 0` / `REQUEST = 1` / `SINGLETON = 2` |
| T16-04 | back-compatibility | the existing suite passes unmodified, including `tests/integration/test_nested_scopes.py` |
| T16-05 | a custom member in `@injectable` | a `job` provider resolves and is cached at the job node |
| T16-06 | a custom member in `register(scope=)` | the same, via the imperative spelling |
| T16-07 | a custom member in `register_custom` | a factory provider with a custom `NODE` scope is cached; one with an untracked level is refused |
| T16-08 | a custom member in an override plan | narrowing within the ladder is accepted, widening raises `scope_widen` |
| T16-09 | carrier dispatch — `CONTAINER` | two open scopes hand out the same instance; `shutdown()` tears it down once |
| T16-10 | carrier dispatch — `NODE` | a level's instance is cached per node and torn down by that node's `close()` |
| T16-11 | `unknown_scope` | a foreign `IntEnum` member raises `LifecycleConfigError`, never a transient; `detail["known"]` lists the ladder |
| T16-12 | no silent scope leak | the §1.2 program raises instead of constructing four untorn instances |
| T16-13 | named levels | `scope(level="job")` stores `ResolutionScope.level`, and `level` is a ladder member |
| T16-14 | order check | an explicit child level whose rank is not strictly lower than its parent's raises `level_order` before anything is constructed |
| T16-15 | default level | `scope()` with no `level=` on the default ladder is the `request` level, as today |
| T16-16 | `max_scope_depth` backstop | the cap still fires for a valid order repeated too deep, and still raises `depth_exceeded` |
| T16-17 | no `AttributeError` from an error path | the §1.4 graph raises `DIScopeViolationError` with ladder names in `detail` |
| T16-18 | rendering is version-stable | `str(scope)`, `detail` values and log lines use `name` on every supported interpreter |
| T16-19 | Reading A (today) | characterised on the default ladder: an instance first touched at a same-level child dies with that child and is rebuilt above it — and Reading B produces the same observation there |
| T16-20 | Reading B (proposed) | on a multi-`NODE` ladder: one instance, owned by the declared level, torn down when that level closes; a provider whose level is not open raises `level_not_open` |
| T16-21 | deprecation paths | `Scope.label` still returns the name; `carrier` predicates answer for every ladder member |
| T16-22 | `strict_request_scope` on a custom ladder | with no `request` member it applies to every `NODE` level (§5.9), and its error names the provider's level |
| T16-23 | two containers, two ladders | each container validates against its own ladder; a scope from the other ladder raises `unknown_scope` |
| T16-24 | value-token seeding | seeding is `carrier is Carrier.CONTAINER`, so a custom container level is seeded like `SINGLETON` |
| T16-25 | conformance suite | the behaviour tests (register, compile narrowing, caching, teardown order, scope tree, overrides, error rendering) pass under all three ladders: default, four-level `ScopeDef` with non-built-in names, `from_enum` over sparse ranks that never imports `Scope` |
| T16-26 | `from_enum` | an `IntEnum`, a plain `Enum` and a non-integer-valued enum each build a ladder; ranks, lower-case names and carriers are as declared; `@injectable(scope=Enum.MEMBER)` resolves with no `ScopeSet[...]` lookup |
| T16-27 | independence gate | an AST walk of `lauren_di/` finds `Scope` referenced only in `types.py` and the one default-ladder expression, and finds no `isinstance(…, Scope)` / `isinstance(…, ScopeDef)` |
| T16-28 | duck-typed scope | a frozen dataclass and a `NamedTuple` with `name` / `rank` / `carrier`, neither deriving from a lauren-di type, work as ladder levels end to end |
| T16-29 | no hard-wired vocabulary | a ladder with no level named `request`, `singleton` or `transient` compiles, caches, tears down and renders errors; `strict_request_scope` applies to its narrowest `NODE` level |
| T16-30 | aliases | `DbScope.CONNECTION` (a library enum) registers on a ladder that aliases it to `request`; an unmapped member raises `unknown_scope` with the held aliases in `detail` |
| T16-31 | two libraries, one container | two foreign scope enums aliased into one ladder coexist and resolve at the levels each alias names |
| T16-32 | `level=` must be a node level | `scope(level="app")` on a `CONTAINER` level raises `level_not_node`; an omitted `level=` at a child inherits the parent's level and `scoped.scope().scope()` still nests to any depth (PRD 15 unchanged) |
| T16-33 | typing | a negative fixture (`tests/typing_negative/scope_misuse.py`, run through `mypy --strict` by `tests/unit/test_scope_protocol.py`; its one `run_mypy` function is what a pyright/ty port replaces): an object lacking `carrier` passed as `scope=` is a type error; a `ScopeDef`, `Scope`, a user dataclass and a `NamedTuple` are accepted (`tests/typing/reveal_scopes.py`, checked by `nox -s typing`) |
| T16-34 | protocol shape | `ScopeLike`'s attribute set is exactly `{name, rank, carrier}`; the test names the major-version rule so widening it is a deliberate edit |
| T16-35 | host adapters | every `examples/apps/*` adapter opens `scope(level=…)` from configuration with no literal `"request"`; one example runs on a custom ladder |
| T16-36 | downstream: an app with its own `IntEnum` lifetimes | `from_enum`, never importing `Scope`: request → job → transaction, cached and read-through, `values=` seeded, an async generator provider cleaned up, teardown innermost node first and newest first |
| T16-37 | downstream: libraries with their own scope enums | two libraries mapped with `aliases=`; an unmapped member fails at registration and the message names the enum (`DbScope.SAVEPOINT`), the known levels, the aliases held and the fix |
| T16-38 | downstream: duck-typed scopes | a frozen dataclass and a `NamedTuple` as ladders end to end |
| T16-39 | downstream: a v0 program | `Scope` numbers, `label`, JSON, sorting, nesting, `max_scope_depth`, `strict_request_scope` unchanged; an old-style foreign `IntEnum` now fails with `unknown_scope` |
| T16-40 | downstream: misuse | wrong narrowing direction, container `level=`, a child not narrower, a level not open, a mistyped level name (did-you-mean), bad ladders, two ladders: every one a `DIError` with a readable message |
| T16-41 | downstream: concurrency | 40 tasks on a custom ladder: per-node isolation, one app-level instance, exactly one teardown per node under cancellation and under a raising provider, no leaked seeded values |
| T16-42 | downstream: typing | a consumer file type-checks against the *installed* wheel under `mypy --strict` and ty; four marked misuses are rejected by both |
| T16-43 | downstream: public API only | an AST gate over the downstream programs and tests: no `lauren_di._*` import, no private attribute |
| T16-44 | downstream: hosts | an ASGI-style app and a CLI open `scope(level=...)` per unit; two containers with two ladders do not interfere |
| T16-45 | downstream: the wheel | the personas run as separate processes in a fresh venv under `-W error` and report exactly what the checkout reports |
| T16-46 | downstream: packaging surface | the installed `__all__` has the four new names and nothing private, `DEFAULT_LADDER` is the bare container's ladder and not exported, no third-party module loads |
| T16-47 | downstream: documented examples | the PRD 16 fragments (§5.2, §5.3 ×2, §5.10, §5.12) and the guides' executed scope examples run verbatim in the wheel |

### 10.2 Gates

- `nox -s tests` on 3.10 … 3.14 with the existing suites **unmodified**, which is
  what makes G2 a gate rather than a claim.
- `nox -s coverage` must stay at or above `fail_under = 85.0` (measured 89.12 %
  on `6869291`); the new protocol needs its own unit tests, not incidental cover.
- `nox -s typecheck` — `ScopeDef`/`ScopeSet` are typed surface, and PRD 01's
  exported-symbol table gains three rows that `tests/docs/test_prd_03_examples.py`
  and the `symbols` check in `prds/check_consistency.py` both read.
- `nox -s prds` — this page's ten sections, links, cross-references and D-71 …
  D-78 register rows.
- `nox -s llms_check` after the corpus regeneration in §9.

### 10.3 Acceptance traceability

| Goal | Cases |
|---|---|
| G1 | `T16-01`, `T16-02` |
| G2 | `T16-03`, `T16-04` |
| G3 | `T16-05`, `T16-06`, `T16-07`, `T16-08` |
| G4 | `T16-09`, `T16-10` |
| G5 | `T16-11`, `T16-12`, `T16-23` |
| G6 | `T16-13`, `T16-14`, `T16-15`, `T16-16`, `T16-32` |
| G7 | `T16-17`, `T16-18`, `T16-21` |
| G8 | `T16-19`, `T16-20` |
| G9 | `T16-25`, `T16-27`, `T16-29` |
| G10 | `T16-26`, `T16-28`, `T16-01` |
| G11 | `T16-30`, `T16-31` |
| G12 | `T16-25` |
| G13 | `T16-33`, `T16-34` |

### 10.4 Where each case is asserted (as built)

| Case | File |
|---|---|
| T16-01, T16-02, T16-03, T16-21, T16-26, T16-28 | `tests/unit/test_scope_ladder.py` |
| T16-27 (and the foreign-kit half of T16-25) | `tests/unit/test_scope_independence.py` |
| T16-33, T16-34 | `tests/unit/test_scope_protocol.py`, with `tests/typing/reveal_scopes.py` and `tests/typing_negative/scope_misuse.py` |
| T16-25, and the three-ladder form of T16-09, T16-10, T16-13, T16-15, T16-16, T16-22, T16-24, T16-29 | `tests/integration/test_scope_conformance.py` (ladders in `tests/scope_kits.py`, `tests/scope_kits_foreign.py`) |
| T16-05 … T16-08, T16-10 … T16-20, T16-22 … T16-24, T16-29 … T16-32 | `tests/integration/test_extensible_scopes.py` |
| T16-35 | `tests/integration/hosts/test_scope_levels.py`, `examples/11_custom_scope_ladder.py` (run by `tests/examples/test_examples.py`) |
| T16-04 | the pre-existing suite, unmodified except for count pins, one signature row and one message (`42` public names, `12` examples, `131` PRD blocks, `level` in the `scope()` signature, "cannot use the transient scope") |
| T16-36 … T16-47 | `tests/e2e_downstream/` (programs under `programs/`, marker `downstream`; the wheel fixtures are shared with `tests/packaging` through `tests/wheel_fixtures.py`) |
