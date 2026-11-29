"""A downstream project file, type-checked against the *installed* package.

PERSONA: a consumer who ``pip install``s lauren-di and runs mypy/ty over their own code.
``tests/e2e_downstream/test_consumer_typing.py`` copies this file next to nothing else,
points the checker at a fresh venv holding only the wheel, and requires zero errors; the
repo's own ``nox -s typing`` checks it as part of ``tests/typing`` as well.

Accepted here: ``ScopeDef``, ``ScopeSet``, ``ScopeSet.from_enum``, a library enum as
``scope=``, a user dataclass as a scope, and ``scope.level`` typed as a ``ScopeLike``.
The rejected counterparts are in ``tests/typing_negative/consumer_scope_misuse.py``.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass

from lauren_di import (
    Carrier,
    DIContainer,
    ResolutionScope,
    ScopeDef,
    ScopeLike,
    ScopeSet,
    injectable,
)


class LibScope(enum.Enum):  # a third-party library's own scope type
    CONNECTION = "connection"


@injectable(scope=LibScope.CONNECTION)  # accepted: the application maps it with aliases=
class Pool: ...


class Lifetime(enum.IntEnum):  # the application's own enum
    JOB = 20
    APP = 40


@dataclass(frozen=True)
class Mine:  # a duck-typed scope
    name: str
    rank: int
    carrier: Carrier


@injectable(scope=Lifetime.JOB)
class Work: ...


@injectable(scope=Mine("unit", 1, Carrier.NODE))
class Unit: ...


APP_SCOPES = ScopeSet(
    ScopeDef("request", 1, Carrier.NODE),
    ScopeDef("app", 2, Carrier.CONTAINER),
    aliases={LibScope.CONNECTION: "request"},
)
FROM_ENUM = ScopeSet.from_enum(
    Lifetime, carriers={"JOB": Carrier.NODE, "APP": Carrier.CONTAINER}, default="app"
)


async def serve() -> None:
    container = DIContainer(scopes=APP_SCOPES)
    container.register(Pool)
    request: ResolutionScope = container.scope(level="request")
    level: ScopeLike = request.level
    name: str = request.level.name
    rank: int = request.level.rank
    carrier: Carrier = request.level.carrier
    pool: Pool = await request.resolve(Pool)
    child = request.scope()
    print(level, name, rank, carrier, pool, child.level.name, FROM_ENUM.default.name)
