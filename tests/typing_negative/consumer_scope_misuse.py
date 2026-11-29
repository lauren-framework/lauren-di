"""Four type errors a downstream will make with the scope API, and nothing else.

Companion of ``tests/typing/consumer_scopes.py``. Like ``resolve_misuse.py`` it sits
outside every checked root, so the green run stays green; the downstream typing test
copies it to a clean directory and requires the checker to report exactly these four
(one per marked line), under mypy ``--strict`` and under ty.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass

from lauren_di import Carrier, DIContainer, ScopeDef, ScopeSet, injectable


@dataclass(frozen=True)
class NoCarrier:
    name: str
    rank: int


class Life(enum.IntEnum):
    JOB = 20


@injectable(scope=NoCarrier("job", 1))  # ERROR 1: not a ScopeLike (no carrier), not an enum
class Job: ...


bad_def = ScopeDef("x", "1", Carrier.NODE)  # ERROR 2: rank must be an int


def level_is_typed(container: DIContainer) -> int:
    return container.scope().level.name  # ERROR 3: the level's name is a str


ladder = ScopeSet.from_enum(Life, carriers=42)  # ERROR 4: carriers is a mapping or a callable
