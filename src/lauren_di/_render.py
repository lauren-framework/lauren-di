"""Leaf helpers that render a token or target for a message.

A module with no intra-package imports, so ``_container`` and ``_scope`` can both
read it without importing each other.
"""

from __future__ import annotations

from typing import Any

__all__: list[str] = []


def _describe(target: Any) -> str:
    """Pretty-name a class or function for error messages."""
    name = getattr(target, "__name__", None)
    if name is not None:
        return str(name)
    return str(target)
