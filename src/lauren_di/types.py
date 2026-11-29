"""Public value types shared by the container and its consumers.

This module deliberately holds only data: the scope protocol (:class:`Carrier`,
:class:`ScopeLike`, :class:`ScopeDef`, :class:`ScopeSet`), :class:`Scope` (the
default ladder), the :data:`Depends` spelling alias and two structural aliases
used by module visibility.  Keeping them here means ``from lauren_di import
Scope`` works without importing the container.

It is also the **only** module that names :class:`Scope` (PRD 16 §5.11): the
container, the compiler, the scope tree and every message read a scope through
``name`` / ``rank`` / ``carrier`` of a level of the container's ladder, and
``tests/unit/test_scope_independence.py`` fails on any other reference.
"""

from __future__ import annotations

import difflib
import enum
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from typing import Any, Protocol, TypeAlias, runtime_checkable

from ._errors import LifecycleConfigError

__all__ = [
    "Carrier",
    "Depends",
    "Grant",
    "Owner",
    "Scope",
    "ScopeDef",
    "ScopeLike",
    "ScopeSet",
]


class Carrier(enum.Enum):
    """Where an instance of a scope lives (PRD 16 §5.5, D-73).

    The vocabulary is closed: it is exactly the three outcomes the runtime has,
    so teardown order stays a property the library can test.
    """

    CONTAINER = "container"
    """One per :class:`~lauren_di.DIContainer`; torn down by ``shutdown()``."""

    NODE = "node"
    """One per open scope node of the level; torn down when that node closes."""

    NONE = "none"
    """Never cached and never torn down (a transient level)."""


@runtime_checkable
class ScopeLike(Protocol):
    """The whole contract a scope must satisfy: three read-only attributes.

    The shape is pinned (D-84): widening it is a major-version change, and
    ``tests/unit/test_scope_protocol.py`` names that rule. Rank rises with
    lifetime: the narrowest level has the lowest rank.
    """

    @property
    def name(self) -> str:
        """The level's name, unique within a ladder."""
        ...

    @property
    def rank(self) -> int:
        """The level's position; a consumer may not outlive a lower rank."""
        ...

    @property
    def carrier(self) -> Carrier:
        """Where instances of this level are stored."""
        ...


@dataclass(frozen=True, slots=True)
class ScopeDef:
    """The ready-made :class:`ScopeLike`: a name, a rank and the owning carrier."""

    name: str
    rank: int
    carrier: Carrier

    def __str__(self) -> str:
        """The name, never enum formatting: messages must be version-stable."""
        return self.name


class Scope(enum.IntEnum):
    """The default ladder: three levels, narrowest to widest lifetime.

    ``TRANSIENT = 0``, ``REQUEST = 1`` and ``SINGLETON = 2`` are unchanged, and a
    member is still an ``int``, so ``Scope.REQUEST == 1``, ordering and JSON
    round-tripping keep working. It satisfies :class:`ScopeLike` by *having*
    ``name`` / ``rank`` / ``carrier`` (PRD 16 §5.2); nothing is wrapped.

    The numeric order is load-bearing: the compiler rejects an edge whose
    consumer rank is **greater** than its dependency's, because that consumer
    would outlive the instance it received.

    >>> Scope.TRANSIENT < Scope.REQUEST < Scope.SINGLETON
    True
    >>> Scope.SINGLETON > Scope.REQUEST   # singleton -> request: rejected
    True
    >>> Scope.REQUEST.name, Scope.REQUEST.rank, Scope.REQUEST.carrier.value
    ('request', 1, 'node')

    ``name`` is the stable lowercase name (``"singleton"``, ``"request"``,
    ``"transient"``) that messages and logs use, instead of ``IntEnum``'s
    version-dependent formatting.
    """

    TRANSIENT = 0
    REQUEST = 1
    SINGLETON = 2

    @property
    def name(self) -> str:  # ty: ignore[incompatible-property-override]
        """The lowercase name of this level (the :class:`ScopeLike` ``name``)."""
        return self._name_.lower()

    @property
    def rank(self) -> int:
        """The level's rank: its integer value."""
        return int(self)

    @property
    def carrier(self) -> Carrier:
        """Where instances of this level live."""
        return _CARRIERS[self]

    @property
    def label(self) -> str:
        """Deprecated alias of :attr:`name`; removed in the next major (PRD 16 §5.9)."""
        return self.name

    def __str__(self) -> str:
        """The name, not ``IntEnum``'s numeric rendering (PRD 03 L-03).

        ``IntEnum.__str__`` changed across Python versions (``"1"`` on 3.11+,
        ``"Scope.REQUEST"`` before); routing ``str()`` through ``name`` keeps log
        lines stable on every supported interpreter.
        """
        return self.name


_CARRIERS: dict[Scope, Carrier] = {
    Scope.TRANSIENT: Carrier.NONE,
    Scope.REQUEST: Carrier.NODE,
    Scope.SINGLETON: Carrier.CONTAINER,
}


def _key(value: Any) -> tuple[type[Any], Any]:
    """The lookup key for a scope value: its type *and* its value.

    A bare ``dict`` lookup would treat ``Other.X = 2`` (a foreign ``IntEnum``) and
    ``Scope.SINGLETON`` as the same key, because ``IntEnum`` members compare as
    their ints. That is exactly the silent coincidence PRD 16 §1.2 removes, so
    the type is part of the key.
    """
    return (type(value), value)  # pyright: ignore[reportUnknownVariableType]


def _render(value: Any) -> str:
    """A stable rendering of any scope value for a message.

    A foreign enum member renders as ``Type.MEMBER``: two libraries may both have a
    member called ``CONNECTION``, and a bare name would not say whose it is.
    """
    if isinstance(value, str):
        return value
    name = getattr(value, "name", None)
    if isinstance(value, enum.Enum) and not isinstance(value, ScopeLike):
        return f"{type(value).__name__}.{value.name}"
    if isinstance(name, str) and name:
        return name
    return repr(value)


def _ladder_error(problem: str, levels: list[Any], **extra: Any) -> LifecycleConfigError:
    ranks = [r for r in (getattr(lv, "rank", None) for lv in levels) if isinstance(r, int)]
    names = [n for n in (getattr(lv, "name", None) for lv in levels) if isinstance(n, str)]
    detail: dict[str, Any] = {
        "reason": "invalid_ladder",
        "problem": problem,
        "ranks": ranks,
        "names": names,
    }
    detail.update(extra)
    return LifecycleConfigError(f"invalid scope ladder: {problem}", detail=detail)


class ScopeSet:
    """An ordered, validated, frozen ladder of :class:`ScopeLike` levels.

    Levels are held narrowest first (ascending rank). Construction validates the
    ladder once (``invalid_ladder``); afterwards the set is immutable, and a
    container built with ``scopes=`` never consults anything else to decide what
    a scope means (PRD 16 §5.4, §5.11).

    ``default`` names the level a bare ``register(X)`` gets (the widest
    ``Carrier.CONTAINER`` level when omitted), and ``aliases`` maps any hashable
    foreign scope value onto a level, so a library's own scope type and an
    application's ladder need not agree (§5.12).
    """

    __slots__ = ("_aliases", "_by_name", "_default", "_index", "_levels")

    def __init__(
        self,
        *levels: ScopeLike | ScopeSet,
        default: ScopeLike | str | None = None,
        aliases: Mapping[object, ScopeLike | str] | None = None,
    ) -> None:
        flat: list[Any] = []
        inherited: list[tuple[Any, Any]] = []
        for item in levels:
            if isinstance(item, ScopeSet):
                flat.extend(item._levels)
                inherited.extend(item._alias_items())
            else:
                flat.append(item)
        for level in flat:
            self._validate_level(level, flat)
        ranks = [lv.rank for lv in flat]
        names = [lv.name for lv in flat]
        if len(set(names)) != len(names):
            dup = sorted({n for n in names if names.count(n) > 1})
            raise _ladder_error(f"duplicate level name {dup[0]!r}", flat)
        if len(set(ranks)) != len(ranks):
            dup_ranks = sorted({r for r in ranks if ranks.count(r) > 1})
            raise _ladder_error(f"duplicate rank {dup_ranks[0]}", flat)
        ordered = tuple(sorted(flat, key=lambda lv: lv.rank))
        if not any(lv.carrier is Carrier.CONTAINER for lv in ordered):
            raise _ladder_error("a ladder needs at least one Carrier.CONTAINER level", flat)
        self._levels: tuple[Any, ...] = ordered
        self._by_name: dict[str, Any] = {lv.name: lv for lv in ordered}
        self._index: dict[tuple[type[Any], Any], Any] = {_key(lv): lv for lv in ordered}
        self._aliases: dict[tuple[type[Any], Any], Any] = {}
        for raw_key, target in [*inherited, *(aliases or {}).items()]:
            self._add_alias(raw_key, target, flat)
        if default is None:
            self._default: Any = [lv for lv in ordered if lv.carrier is Carrier.CONTAINER][-1]
        else:
            found = self._lookup(default)
            if found is None:
                raise _ladder_error(f"default {_render(default)!r} is not a level", flat)
            self._default = found

    # -- construction helpers ----------------------------------------------

    @staticmethod
    def _validate_level(level: Any, everything: list[Any]) -> None:
        if not isinstance(level, ScopeLike):
            raise _ladder_error(
                f"{level!r} is not a ScopeLike (needs name, rank and carrier)", everything
            )
        # Runtime guards: a ladder is built from user objects the protocol only
        # *annotates*, so the attributes are checked, not trusted.
        if not isinstance(level.name, str) or not level.name:  # pyright: ignore[reportUnnecessaryIsInstance]
            raise _ladder_error(f"{level!r} has no non-empty str name", everything)
        if not isinstance(level.rank, int) or isinstance(level.rank, bool):  # pyright: ignore[reportUnnecessaryIsInstance]
            raise _ladder_error(f"level {level.name!r} has a non-int rank", everything)
        if not isinstance(level.carrier, Carrier):  # pyright: ignore[reportUnnecessaryIsInstance]
            raise _ladder_error(f"level {level.name!r} has a non-Carrier carrier", everything)
        try:
            hash(level)
        except TypeError:
            raise _ladder_error(f"level {level.name!r} is not hashable", everything) from None

    def _add_alias(self, raw_key: Any, target: Any, everything: list[Any]) -> None:
        try:
            hash(raw_key)
        except TypeError:
            raise _ladder_error(f"alias key {raw_key!r} is not hashable", everything) from None
        level = self._lookup(target)
        if level is None:
            raise _ladder_error(
                f"alias {_render(raw_key)!r} targets {_render(target)!r}, which is not a level",
                everything,
            )
        self._aliases[_key(raw_key)] = level

    def _alias_items(self) -> list[tuple[Any, Any]]:
        return [(key[1], level) for key, level in self._aliases.items()]

    @classmethod
    def from_enum(
        cls,
        enum_type: type[enum.Enum],
        carriers: Mapping[str, Carrier] | Callable[[Any], Carrier],
        *,
        default: str | None = None,
    ) -> ScopeSet:
        """Build a ladder from an enum the application already has (PRD 16 §5.3).

        The rank is ``int(member)`` for an integer enum, an integer ``.value``
        when every member has one, and definition order otherwise; the level name
        is ``member.name.lower()``; the carrier comes from ``carriers`` (a mapping
        keyed by member name, or a callable of the member). Each member is
        registered as an **alias** of the level it produced, so
        ``@injectable(scope=Enum.MEMBER)`` resolves with no lookup.
        """
        members = list(enum_type)
        by_value = all(isinstance(m.value, int) and not isinstance(m.value, bool) for m in members)
        built: list[ScopeDef] = []
        alias_map: dict[object, ScopeLike | str] = {}
        for position, member in enumerate(members):
            if isinstance(carriers, Mapping):
                if member.name not in carriers:
                    raise _ladder_error(
                        f"no carrier declared for {enum_type.__name__}.{member.name}", built
                    )
                carrier = carriers[member.name]
            else:
                carrier = carriers(member)
            rank = int(member.value) if by_value else position
            level = ScopeDef(member.name.lower(), rank, carrier)
            built.append(level)
            alias_map[member] = level
        return cls(*built, default=default, aliases=alias_map)

    # -- lookup -------------------------------------------------------------

    def _lookup(self, value: Any) -> Any:
        try:
            key = _key(value)
            level = self._index.get(key)
            if level is None:
                level = self._aliases.get(key)
        except TypeError:  # unhashable: cannot be a level or an alias key
            return None
        if level is not None:
            return level
        if isinstance(value, str):
            return self._by_name.get(value)
        if isinstance(value, ScopeLike):
            candidate = self._by_name.get(value.name)
            if candidate is not None and candidate.rank == value.rank:
                return candidate
        return None

    def lookup(self, value: object) -> ScopeLike | None:
        """The level ``value`` denotes in this ladder, or ``None``."""
        found: ScopeLike | None = self._lookup(value)
        return found

    def resolve(self, value: object) -> ScopeLike:
        """Canonicalise ``value`` to this ladder's own level (PRD 16 §5.4).

        In order: a level of the ladder; a key of its ``aliases``; a level name;
        a :class:`ScopeLike` whose ``(name, rank)`` equals a level's. Anything
        else is ``LifecycleConfigError(reason="unknown_scope")``.
        """
        found = self._lookup(value)
        if found is None:
            known = list(self._by_name)
            aliases = [_render(k[1]) for k in self._aliases]
            detail: dict[str, Any] = {
                "reason": "unknown_scope",
                "scope": _render(value),
                "known": known,
            }
            hint = ""
            if aliases:
                detail["aliases"] = aliases
                hint = f"; aliases held: {', '.join(aliases)}"
            shown = _render(value)
            if isinstance(value, str):  # a mistyped level name: suggest, do not lecture
                close = difflib.get_close_matches(value, known, n=1)
                advice = f"; did you mean {close[0]!r}?" if close else ""
            else:  # a foreign scope: say how to map it
                advice = f". Map it with ScopeSet(..., aliases={{{shown}: '<level>'}})"
            raise LifecycleConfigError(
                f"scope {shown!r} is not a level of this container's ladder "
                f"(known: {', '.join(known)}{hint}){advice}",
                detail=detail,
            )
        level: ScopeLike = found
        return level

    def __getitem__(self, key: object) -> ScopeLike:
        found = self._lookup(key)
        if found is None:
            raise KeyError(
                f"unknown scope {_render(key)!r}; known levels: {', '.join(self._by_name)}"
            )
        level: ScopeLike = found
        return level

    def __contains__(self, value: object) -> bool:
        return self._lookup(value) is not None

    def __iter__(self) -> Iterator[ScopeLike]:
        return iter(self._levels)

    def __len__(self) -> int:
        return len(self._levels)

    def __repr__(self) -> str:
        return f"ScopeSet({', '.join(f'{lv.name}={lv.rank}' for lv in self._levels)})"

    # -- the facts the container reads --------------------------------------

    @property
    def levels(self) -> tuple[ScopeLike, ...]:
        """Every level, narrowest first."""
        return tuple(self._levels)

    @property
    def names(self) -> tuple[str, ...]:
        """Every level name, narrowest first."""
        return tuple(self._by_name)

    @property
    def default(self) -> ScopeLike:
        """The level a bare ``register(X)`` gets."""
        level: ScopeLike = self._default
        return level

    @property
    def container_level(self) -> ScopeLike:
        """The widest ``Carrier.CONTAINER`` level: where a registered value lives."""
        found: ScopeLike = [lv for lv in self._levels if lv.carrier is Carrier.CONTAINER][-1]
        return found

    @property
    def default_node(self) -> ScopeLike | None:
        """The narrowest ``Carrier.NODE`` level: what ``scope()`` opens at a root."""
        for lv in self._levels:
            if lv.carrier is Carrier.NODE:
                found: ScopeLike = lv
                return found
        return None


#: The default ladder: ``DIContainer()`` and ``DIContainer(scopes=DEFAULT_LADDER)``
#: are the same container (PRD 16 §5.2).
DEFAULT_LADDER = ScopeSet(Scope.TRANSIENT, Scope.REQUEST, Scope.SINGLETON)


class _DependsAlias:
    """Spelling-only alias for a dependency annotation.

    ``Depends[T]`` evaluates to ``T`` itself, so no marker object and no
    ``Annotated`` wrapper reaches the container.  The spelling exists for
    readers coming from FastAPI and for symmetry with ``Inject``; the
    runtime token is always the bare type.

    It is a *runtime* spelling: a subscripted value is not a type expression,
    so neither mypy nor pyright accepts ``x: Depends[T]``.  A class cannot
    stand in either — ``Depends[T]`` would then mean the wrapper rather than
    ``T``, and a function provider is not a valid type argument — so a typed
    codebase annotates the resolved type, which is the same token (PRD 01
    §5.5).

    There is exactly **one** subscription path.  :data:`Depends` is an
    *instance*, so ``Depends[T]`` dispatches to :meth:`__getitem__` on it; the
    private class is never subscripted, so it deliberately defines no
    ``__class_getitem__``.  One was carried for a while and never ran — an
    unreachable branch on the single path that must stay identity-only is a
    liability, not a feature — so it was deleted rather than exercised, and
    this class is intentionally not subscriptable as a type (PRD 04 §5.2).
    """

    __slots__ = ()

    def __getitem__(self, item: Any) -> Any:
        return item

    def __repr__(self) -> str:
        return "Depends"


Depends = _DependsAlias()
"""``Depends[T] is T`` — a spelling alias, not a marker (D-25)."""

#: The module class that declared a row, or ``None`` for a global row.
Owner: TypeAlias = type | None

#: One visible-set entry: a token (all rows bound to it) or a
#: ``(token, owner)`` row address.
Grant: TypeAlias = Any | tuple[Any, type]
