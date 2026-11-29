"""The three ladders the conformance suite runs under (PRD 16 §5.11, T16-25).

The default ladder lives here, next to the two foreign ones from
:mod:`scope_kits_foreign`, so a test parametrised over :data:`KITS` runs the same
behaviour three times. A behaviour that passes only on the default ladder is, by
definition, a constraint ``Scope`` imposes (D-82).
"""

from __future__ import annotations

from lauren_di import Scope
from lauren_di.types import DEFAULT_LADDER
from scope_kits_foreign import DEFS, FROM_ENUM, Kit

DEFAULT = Kit(
    id="default",
    ladder=DEFAULT_LADDER,
    untracked=Scope.TRANSIENT,
    node=Scope.REQUEST,
    container=Scope.SINGLETON,
)

KITS: tuple[Kit, ...] = (DEFAULT, DEFS, FROM_ENUM)

__all__ = ["DEFAULT", "DEFS", "FROM_ENUM", "KITS", "Kit"]
