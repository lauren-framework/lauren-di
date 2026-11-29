# Bring your own scope

`lauren_di` does not own your vocabulary. A scope is anything with three read-only
attributes (`name`, `rank`, `carrier`), a **ladder** (`ScopeSet`) is an ordered,
validated set of them, and the container reads a scope only through those
attributes. This page is for three people:

- an **application** that already has a lifetime enum and does not want to rewrite it;
- a **library** that ships providers and cannot know the application's ladder;
- anyone building a ladder from scratch who wants the rules in one place
  ([custom levels](scopes.md#custom-levels) is the short form).

## The contract

<!-- docs-contract: fragment -->
```python
class ScopeLike(Protocol):          # runtime_checkable, exactly three attributes
    @property
    def name(self) -> str: ...      # unique in the ladder
    @property
    def rank(self) -> int: ...      # rises with lifetime; need not be contiguous
    @property
    def carrier(self) -> Carrier: ...   # CONTAINER, NODE or NONE
```

Nothing inherits from, or imports, a `lauren_di` base class. `ScopeDef(name, rank,
carrier)` is the ready-made frozen value object; a frozen dataclass, a `NamedTuple` or
a plain class of your own works the same way:

<!-- docs-contract: run -->
```python
from typing import NamedTuple

from lauren_di import Carrier, DIContainer, ScopeDef, ScopeLike, ScopeSet


class Mine:  # your type: no lauren_di base class, just three attributes
    def __init__(self, name: str, rank: int, carrier: Carrier) -> None:
        self.name, self.rank, self.carrier = name, rank, carrier


class Pair(NamedTuple):
    name: str
    rank: int
    carrier: Carrier


mine = Mine("unit", 1, Carrier.NODE)
pair = Pair("fleet", 2, Carrier.CONTAINER)
assert isinstance(mine, ScopeLike) and isinstance(pair, ScopeLike)

ladder = ScopeSet(mine, pair, ScopeDef("batch", 0, Carrier.NONE))
assert ladder.names == ("batch", "unit", "fleet")  # narrowest first, whatever the order given
assert ladder.default is pair  # the widest CONTAINER level, so a bare `register(X)` is a singleton
assert DIContainer(scopes=ladder).scopes is ladder
```

A ladder is validated once, when it is built. `LifecycleConfigError(reason=
"invalid_ladder")` names the problem in `detail["problem"]`: a duplicate name or rank,
a member that is not a `ScopeLike`, a rank that is not an `int`, an unhashable level, a
`default` or alias target that is not a level, or a ladder with no `Carrier.CONTAINER`
level (a container with nowhere to keep a value). Sparse ranks, no uncached level and
several container levels are all fine.

## An enum you already have: `from_enum`

<!-- docs-contract: run -->
```python
import asyncio
import enum

from lauren_di import Carrier, DIContainer, ScopeSet, injectable


class Lifetime(enum.IntEnum):  # the application's own type, unchanged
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


@injectable(scope=Lifetime.JOB)  # the member, used directly: no ScopeSet[...] lookup
class UnitOfWork:
    pass


async def main() -> None:
    container = DIContainer(scopes=Ladder)
    row = container.register(UnitOfWork)
    assert row.scope is Ladder["job"]  # canonicalised to the ladder's own level
    async with container.scope(level=Lifetime.JOB) as job:  # a member, a name or a level
        assert await job.resolve(UnitOfWork) is await job.resolve(UnitOfWork)


assert [lv.rank for lv in Ladder] == [10, 20, 30, 40]  # your numbers, with room to insert
asyncio.run(main())
```

`from_enum` reads `int(member)` (or an integer `.value`, or definition order for an enum
with other values) as the **rank**, `member.name.lower()` as the **level name**, takes
the **carrier** from the mapping or from a callable `carriers=lambda member: ...`, and
records each member as an **alias** of the level it produced. A plain `Enum`, a string
enum and an `IntEnum` all work; none of them has to import `Scope`.

!!! note "Equal numbers are not equal scopes"
    A foreign `IntEnum` member whose value happens to equal `Scope.SINGLETON` is **not**
    resolved as the singleton. A scope is looked up by its type *and* its value, so a
    coincidence of numbers can never put an instance somewhere nothing owns it: that was
    the silent leak (four constructs, zero teardowns) that an unrelated enum used to cause.

## A library that does not know the application's ladder

A library decorates its providers before any container exists, with a scope type of its
own, and lets the application decide what those lifetimes mean. `@injectable(scope=X)`
stores `X` unexamined; `register()` resolves it against the container's ladder, in order:
a level of the ladder, a key of its `aliases`, a level name, then a `ScopeLike` whose
`(name, rank)` equals a level's.

<!-- docs-contract: run -->
```python
import enum

from lauren_di import (
    Carrier,
    DIContainer,
    LifecycleConfigError,
    ScopeDef,
    ScopeSet,
    injectable,
)


class DbScope(enum.Enum):  # the library's own scope type; it never imports lauren_di's Scope
    CONNECTION = "connection"
    STATEMENT = "statement"
    SAVEPOINT = "savepoint"


@injectable(scope=DbScope.CONNECTION)
class ConnectionPool:
    pass


@injectable(scope=DbScope.SAVEPOINT)
class Savepoint:
    pass


AppScopes = ScopeSet(
    ScopeDef("transient", 0, Carrier.NONE),
    ScopeDef("request", 1, Carrier.NODE),
    ScopeDef("app", 2, Carrier.CONTAINER),
    aliases={  # the application decides what the library's lifetimes mean here
        DbScope.CONNECTION: "request",
        DbScope.STATEMENT: "transient",
    },
)

container = DIContainer(scopes=AppScopes)
assert container.register(ConnectionPool).scope is AppScopes["request"]

try:
    container.register(Savepoint)  # a lifetime the application has not mapped
except LifecycleConfigError as error:
    assert error.detail["reason"] == "unknown_scope"
    assert error.detail["aliases"] == ["DbScope.CONNECTION", "DbScope.STATEMENT"]
    assert error.detail["known"] == ["transient", "request", "app"]
```

An unmapped member is refused **at registration**, naming the aliases the ladder does
hold, so a library that adds a scope in a minor release fails loudly at the
application's startup and never as a silent leak. Two libraries with two scope types
coexist in one container, because aliases are per ladder and an alias key may be any
hashable object: equality, not a shared base class, is the bridge.

## One ladder per container

A ladder is frozen at construction and belongs to one container; a second container
declares its own. A scope from another ladder is `unknown_scope` unless it carries the
same `(name, rank)`, which is how configuration read back from JSON finds its level.

<!-- docs-contract: run -->
```python
from lauren_di import Carrier, DIContainer, LifecycleConfigError, ScopeDef, ScopeSet, injectable

ours = ScopeSet(ScopeDef("task", 1, Carrier.NODE), ScopeDef("world", 2, Carrier.CONTAINER))
theirs = ScopeSet(ScopeDef("step", 1, Carrier.NODE), ScopeDef("site", 2, Carrier.CONTAINER))


@injectable(scope=ours["task"])
class Task:
    pass


DIContainer(scopes=ours).register(Task)
try:
    DIContainer(scopes=theirs).register(Task)
except LifecycleConfigError as error:
    assert error.detail["reason"] == "unknown_scope" and error.detail["known"] == ["step", "site"]
```

## Typing

`scope=` is typed `ScopeLike | None`, so a type checker rejects an object that lacks a
`carrier` at the call site rather than at registration. `ScopeDef`, `Scope` and any
class with the three attributes are accepted. The protocol is a stable public contract of
exactly three attributes: widening it is a major-version change.

## See also

- [scopes and lifecycle](scopes.md) — the narrowing rule, nested scopes and
  [custom levels](scopes.md#custom-levels).
- [errors](../errors.md) — `invalid_ladder`, `unknown_scope`, `level_order`,
  `level_not_node` and `level_not_open`.
- [hosting in a framework](hosting.md) — a host adapter opens a configured level, never
  a literal `"request"`.
