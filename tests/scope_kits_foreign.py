"""Two of the three ladders the conformance suite runs under (PRD 16 §5.11, T16-25).

This module deliberately never imports or names ``lauren_di.Scope``: a ladder in
it is built only from ``ScopeDef`` and from an enum the "application" owns, so a
behaviour that holds here proves the container does not depend on the built-in
three-level vocabulary. ``tests/unit/test_scope_independence.py`` parses this
file and fails if ``Scope`` ever appears in it.

The names are chosen so that none of them is ``request``, ``singleton`` or
``transient`` (T16-29), and the second ladder's ranks are sparse (T16-01).
"""

from __future__ import annotations

import enum
from dataclasses import dataclass
from typing import Any

from lauren_di import Carrier, ScopeDef, ScopeSet


@dataclass(frozen=True)
class Kit:
    """One ladder plus the three scopes the suite needs, spelt as a user would."""

    id: str
    ladder: ScopeSet
    #: ``Carrier.NONE``, ``Carrier.NODE`` (the narrowest) and ``Carrier.CONTAINER``,
    #: each exactly as the application writes it in ``@injectable(scope=...)``.
    untracked: Any
    node: Any
    container: Any
    #: A second node level that is *wider* than ``node``, when the ladder has one.
    wide_node: Any | None = None

    def name_of(self, spelled: Any) -> str:
        """The ladder's own name for a scope the application spelt its own way."""
        return self.ladder.resolve(spelled).name


# -- ladder 2: four ScopeDef levels with non-built-in names -------------------

_EPHEMERAL = ScopeDef("ephemeral", 0, Carrier.NONE)
_UNIT = ScopeDef("unit", 1, Carrier.NODE)
_SESSION = ScopeDef("session", 2, Carrier.NODE)
_PROCESS = ScopeDef("process", 3, Carrier.CONTAINER)

DEFS = Kit(
    id="scopedef",
    ladder=ScopeSet(_EPHEMERAL, _UNIT, _SESSION, _PROCESS),
    untracked=_EPHEMERAL,
    node=_UNIT,
    container=_PROCESS,
    wide_node=_SESSION,
)


# -- ladder 3: the application's own sparse-rank enum -------------------------


class Life(enum.IntEnum):
    """An enum the application already had, ranks 10/20/40, no uncached rank 0."""

    ONCE = 10
    STEP = 20
    EPOCH = 40


FROM_ENUM = Kit(
    id="from_enum",
    ladder=ScopeSet.from_enum(
        Life,
        carriers={
            "ONCE": Carrier.NONE,
            "STEP": Carrier.NODE,
            "EPOCH": Carrier.CONTAINER,
        },
    ),
    untracked=Life.ONCE,
    node=Life.STEP,
    container=Life.EPOCH,
)
