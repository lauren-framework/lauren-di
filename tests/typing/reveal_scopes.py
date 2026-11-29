"""Static-typing fixture for the scope protocol (PRD 16 §5.1, T16-33).

``ScopeLike`` is structural: anything with read-only ``name``, ``rank`` and
``carrier`` is a scope, so every spelling below must type-check *without* any of
them inheriting from, or importing, a ``lauren_di`` type beyond ``Carrier``:

* the shipped ``ScopeDef`` and the ``Scope`` enum;
* a frozen dataclass the application owns;
* a ``NamedTuple``;
* ``ScopeSet.from_enum`` over an enum the application owns.

The object that *lacks* ``carrier`` is rejected in ``tests/typing_negative/
scope_misuse.py``, which sits outside every checked root for the reason
``resolve_misuse.py`` does.

Never executed and never collected by pytest. Run::

    mypy --strict tests/typing/reveal_scopes.py
    pyright tests/typing/reveal_scopes.py

``nox -s typing`` runs both over the whole ``tests/typing/`` directory.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass
from typing import NamedTuple

from lauren_di import (
    Carrier,
    DIContainer,
    ResolutionScope,
    Scope,
    ScopeDef,
    ScopeLike,
    ScopeSet,
    injectable,
)


@dataclass(frozen=True)
class Mine:
    """A downstream scope type: three attributes, no lauren-di base class."""

    name: str
    rank: int
    carrier: Carrier


class Pair(NamedTuple):
    name: str
    rank: int
    carrier: Carrier


class Life(enum.IntEnum):
    ONCE = 10
    STEP = 20
    EPOCH = 40


def every_spelling_is_a_scope_like() -> None:
    a: ScopeLike = ScopeDef("a", 0, Carrier.NONE)
    b: ScopeLike = Scope.REQUEST
    c: ScopeLike = Mine("c", 1, Carrier.NODE)
    d: ScopeLike = Pair("d", 2, Carrier.CONTAINER)
    reveal_type(a)  # expect: ScopeLike
    reveal_type(b)  # expect: ScopeLike
    reveal_type(c)  # expect: ScopeLike
    reveal_type(d)  # expect: ScopeLike


@injectable(scope=ScopeDef("job", 1, Carrier.NODE))
class FromScopeDef: ...


@injectable(scope=Scope.REQUEST)
class FromScope: ...


@injectable(scope=Mine("unit", 1, Carrier.NODE))
class FromDataclass: ...


@injectable(scope=Pair("batch", 1, Carrier.NODE))
class FromNamedTuple: ...


@injectable(scope=Life.STEP)  # an enum member the application maps with `from_enum`
class FromEnumMember: ...


def a_ladder_reads_back_as_scope_like(container: DIContainer) -> None:
    ladder = ScopeSet(ScopeDef("n", 0, Carrier.NONE), Mine("c", 1, Carrier.CONTAINER))
    reveal_type(ladder.default)  # expect: ScopeLike
    reveal_type(ladder["n"])  # expect: ScopeLike
    reveal_type(ladder.default_node)  # expect: ScopeLike | None
    from_enum = ScopeSet.from_enum(
        Life,
        {"ONCE": Carrier.NONE, "STEP": Carrier.NODE, "EPOCH": Carrier.CONTAINER},
    )
    reveal_type(from_enum)  # expect: ScopeSet
    configured = DIContainer(scopes=ladder)
    reveal_type(configured.scopes)  # expect: ScopeSet
    configured.register_class("T", FromDataclass, scope=Mine("c", 1, Carrier.CONTAINER))
    node: ResolutionScope = container.scope(level="job")
    reveal_type(node.level)  # expect: ScopeLike
    reveal_type(node.level.carrier)  # expect: Carrier
