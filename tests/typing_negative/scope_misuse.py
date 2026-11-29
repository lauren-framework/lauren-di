"""The misuse PRD 16 §5.1 / T16-33 says the type checker rejects — and nothing else.

``ScopeLike`` pins exactly three attributes (D-84). An object that has ``name``
and ``rank`` but no ``carrier`` is not a scope, and passing it as ``scope=`` has
to be an *argument* error at the call site, not a ``LifecycleConfigError`` found
at registration. This file is deliberately not part of any green corpus: it sits
outside every root ``[tool.mypy] files`` and ``[tool.pyright] include`` name, for
the reason ``resolve_misuse.py`` does. ``tests/unit/test_scope_protocol.py`` runs
``mypy --strict`` over it and requires exactly this one rejection, and the same
file is what a pyright or ty run would be pointed at.
"""

from __future__ import annotations

from dataclasses import dataclass

from lauren_di import injectable


@dataclass(frozen=True)
class NoCarrier:
    """Has ``name`` and ``rank``; lacks ``carrier``, so it is not a ``ScopeLike``."""

    name: str
    rank: int


@injectable(scope=NoCarrier("job", 1))
class Job: ...
