"""The scope protocol's objects: ladders, lookup, ``Scope`` and ``from_enum`` (PRD 16 §5.1-5.3).

T16-01, T16-02, T16-03, T16-21, T16-26 and T16-28. Nothing here builds a container:
these are the value objects, so a failure points at ``types.py`` and not at the
runtime that reads it.
"""

from __future__ import annotations

import enum
import json
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from typing import Any, NamedTuple

import pytest

from lauren_di import (
    Carrier,
    LifecycleConfigError,
    Scope,
    ScopeDef,
    ScopeLike,
    ScopeSet,
)
from lauren_di.types import DEFAULT_LADDER

pytestmark = pytest.mark.unit

TRANSIENT = ScopeDef("transient", 0, Carrier.NONE)
JOB = ScopeDef("job", 2, Carrier.NODE)
APP = ScopeDef("app", 4, Carrier.CONTAINER)


def invalid(*levels: Any, **kwargs: Any) -> dict[str, object]:
    """Build a ladder that must fail, and return the failure's ``detail``."""
    with pytest.raises(LifecycleConfigError) as caught:
        ScopeSet(*levels, **kwargs)
    assert caught.value.detail["reason"] == "invalid_ladder"
    return caught.value.detail


# -- T16-01: construction --------------------------------------------------------


def test_t16_01_a_ladder_with_sparse_ranks_and_no_uncached_level_builds() -> None:
    ladder = ScopeSet(ScopeDef("a", 10, Carrier.NODE), ScopeDef("b", 99, Carrier.CONTAINER))
    assert ladder.names == ("a", "b")
    assert [lv.rank for lv in ladder] == [10, 99]
    assert len(ladder) == 2


def test_t16_01_levels_are_held_narrowest_first_whatever_the_argument_order() -> None:
    assert ScopeSet(APP, TRANSIENT, JOB).names == ("transient", "job", "app")


def test_t16_01_two_container_levels_are_accepted() -> None:
    ladder = ScopeSet(TRANSIENT, ScopeDef("singleton", 1, Carrier.CONTAINER), APP)
    assert ladder.container_level is APP  # the widest one
    assert ladder.default is APP


def test_t16_01_a_duplicate_name_is_invalid_and_names_the_problem() -> None:
    detail = invalid(ScopeDef("x", 1, Carrier.NODE), ScopeDef("x", 2, Carrier.CONTAINER))
    assert "duplicate level name" in str(detail["problem"])
    assert detail["names"] == ["x", "x"]
    assert detail["ranks"] == [1, 2]


def test_t16_01_a_duplicate_rank_is_invalid() -> None:
    detail = invalid(ScopeDef("x", 1, Carrier.NODE), ScopeDef("y", 1, Carrier.CONTAINER))
    assert "duplicate rank" in str(detail["problem"])


def test_t16_01_a_member_that_is_not_scope_like_is_invalid() -> None:
    invalid("job", APP)
    invalid(object(), APP)


@pytest.mark.parametrize(
    "bad",
    [
        ScopeDef("", 1, Carrier.NODE),
        ScopeDef("x", "1", Carrier.NODE),  # ty: ignore[invalid-argument-type]
        ScopeDef("x", True, Carrier.NODE),
        ScopeDef("x", 1, "node"),  # ty: ignore[invalid-argument-type]
    ],
    ids=["empty-name", "str-rank", "bool-rank", "str-carrier"],
)
def test_t16_01_an_ill_typed_attribute_is_invalid(bad: ScopeDef) -> None:
    invalid(bad, APP)


def test_t16_01_an_unhashable_level_is_invalid() -> None:
    @dataclass
    class Loose:  # a non-frozen dataclass: ``eq=True`` removes ``__hash__``
        name: str = "loose"
        rank: int = 1
        carrier: Carrier = Carrier.NODE

    invalid(Loose(), APP)


def test_t16_01_a_ladder_needs_a_container_level() -> None:
    detail = invalid(TRANSIENT, JOB)
    assert "CONTAINER" in str(detail["problem"])


def test_t16_01_a_dangling_default_or_alias_target_is_invalid() -> None:
    assert "default" in str(invalid(JOB, APP, default="nowhere")["problem"])
    assert "alias" in str(invalid(JOB, APP, aliases={"x": "nowhere"})["problem"])


def test_t16_01_an_unhashable_alias_key_is_invalid() -> None:
    class Odd(Mapping[object, str]):  # a Mapping may yield keys a dict never would
        def __getitem__(self, key: object) -> str:
            return "job"

        def __iter__(self) -> Iterator[object]:
            yield ["unhashable"]

        def __len__(self) -> int:
            return 1

    assert "not hashable" in str(invalid(JOB, APP, aliases=Odd())["problem"])


def test_t16_01_the_detail_is_json_serialisable() -> None:
    json.dumps(invalid(ScopeDef("x", 1, Carrier.NODE), ScopeDef("x", 2, Carrier.CONTAINER)))


def test_t16_01_extending_with_a_ladder_that_collides_says_so() -> None:
    clash = ScopeDef("job", 1, Carrier.NODE)  # rank 1 is the default ladder's `request`
    assert "duplicate rank" in str(invalid(DEFAULT_LADDER, clash)["problem"])
    extended = ScopeSet(DEFAULT_LADDER, ScopeDef("job", 3, Carrier.CONTAINER))
    assert extended.names == ("transient", "request", "singleton", "job")


def test_t16_01_extending_a_ladder_keeps_its_aliases() -> None:
    class Foreign(enum.Enum):
        A = "a"

    base = ScopeSet(JOB, APP, aliases={Foreign.A: "job"})
    assert ScopeSet(base, ScopeDef("wide", 9, Carrier.CONTAINER)).resolve(Foreign.A) is JOB


def test_t16_01_the_default_is_a_level_and_can_be_named() -> None:
    assert ScopeSet(JOB, APP, default="job").default is JOB
    assert ScopeSet(JOB, APP, default=JOB).default is JOB
    assert ScopeSet(JOB, APP).default is APP


# -- T16-02: lookup --------------------------------------------------------------


def test_t16_02_name_and_level_return_the_same_object() -> None:
    ladder = ScopeSet(TRANSIENT, JOB, APP)
    assert ladder["job"] is ladder[JOB] is JOB


def test_t16_02_an_unknown_name_raises_key_error_naming_the_known_levels() -> None:
    ladder = ScopeSet(TRANSIENT, JOB, APP)
    with pytest.raises(KeyError) as caught:
        ladder["nope"]
    assert "transient, job, app" in str(caught.value)


def test_t16_02_membership_and_lookup_never_raise() -> None:
    ladder = ScopeSet(TRANSIENT, JOB, APP)
    assert JOB in ladder
    assert "job" in ladder
    assert "nope" not in ladder
    assert ladder.lookup(["unhashable"]) is None
    assert ladder.lookup("nope") is None
    assert ladder.lookup(JOB) is JOB


def test_t16_02_an_equal_but_distinct_scope_def_resolves_to_the_ladders_own() -> None:
    ladder = ScopeSet(TRANSIENT, JOB, APP)
    twin = ScopeDef("job", 2, Carrier.NODE)
    assert twin is not JOB
    assert ladder.resolve(twin) is JOB


def test_t16_02_a_scope_like_with_the_same_name_and_rank_round_trips() -> None:
    """Step 3 of §5.4: serialised configuration finds its level again."""

    @dataclass(frozen=True)
    class FromConfig:
        name: str
        rank: int
        carrier: Carrier

    ladder = ScopeSet(TRANSIENT, JOB, APP)
    assert ladder.resolve(FromConfig("job", 2, Carrier.NODE)) is JOB
    with pytest.raises(LifecycleConfigError):
        ladder.resolve(FromConfig("job", 3, Carrier.NODE))  # same name, different rank


def test_t16_02_an_int_never_resolves_even_when_the_rank_matches() -> None:
    """``Scope`` members are ``int`` s; a bare ``2`` is not ``Scope.SINGLETON``."""
    with pytest.raises(LifecycleConfigError) as caught:
        DEFAULT_LADDER.resolve(2)
    assert caught.value.detail["reason"] == "unknown_scope"


def test_t16_02_a_foreign_int_enum_with_a_colliding_value_does_not_resolve() -> None:
    """The silent coincidence of PRD 16 §1.2: equal ints are not equal scopes."""

    class Other(enum.IntEnum):
        X = 2  # == Scope.SINGLETON as an int

    assert Other.X == Scope.SINGLETON
    with pytest.raises(LifecycleConfigError) as caught:
        DEFAULT_LADDER.resolve(Other.X)
    assert caught.value.detail["reason"] == "unknown_scope"


def test_t16_02_repr_names_every_level() -> None:
    assert repr(ScopeSet(TRANSIENT, JOB, APP)) == "ScopeSet(transient=0, job=2, app=4)"


# -- T16-03 / T16-21: Scope is the default ladder --------------------------------


def test_t16_03_scope_is_the_default_ladder_with_unchanged_numbers() -> None:
    assert (Scope.TRANSIENT, Scope.REQUEST, Scope.SINGLETON) == (0, 1, 2)
    assert Scope.TRANSIENT < Scope.REQUEST < Scope.SINGLETON
    assert issubclass(Scope, enum.IntEnum)
    assert Scope.REQUEST == 1
    assert json.dumps([Scope.REQUEST]) == "[1]"
    assert sorted([Scope.SINGLETON, Scope.TRANSIENT, Scope.REQUEST]) == list(Scope)
    assert DEFAULT_LADDER.levels == tuple(Scope)
    assert DEFAULT_LADDER.default is Scope.SINGLETON
    assert DEFAULT_LADDER.default_node is Scope.REQUEST


def test_t16_03_scope_members_satisfy_the_protocol_without_being_wrapped() -> None:
    for member in Scope:
        assert isinstance(member, ScopeLike)
        assert isinstance(member, int)
        assert member.rank == int(member)
    assert [m.name for m in Scope] == ["transient", "request", "singleton"]
    assert [m.carrier for m in Scope] == [Carrier.NONE, Carrier.NODE, Carrier.CONTAINER]


def test_t16_21_name_str_and_the_deprecated_label_agree() -> None:
    for member in Scope:
        assert member.name == str(member) == member.label
    assert f"{Scope.REQUEST}" == "request"
    assert repr(Scope.REQUEST) == "<Scope.REQUEST: 1>"
    assert Scope["REQUEST"] is Scope.REQUEST  # the upper-case member map is intact


def test_t16_21_carrier_predicates_answer_for_every_level_of_every_ladder() -> None:
    for member in Scope:
        assert (member.carrier is Carrier.NONE) is (member is Scope.TRANSIENT)
        assert (member.carrier is Carrier.NODE) is (member is Scope.REQUEST)
        assert (member.carrier is Carrier.CONTAINER) is (member is Scope.SINGLETON)


def test_t16_21_scope_def_renders_its_name() -> None:
    assert str(JOB) == "job"
    assert f"{JOB}" == "job"


def test_t16_03_scope_def_is_a_hashable_value_object() -> None:
    assert ScopeDef("job", 2, Carrier.NODE) == JOB
    assert len({JOB, ScopeDef("job", 2, Carrier.NODE)}) == 1
    with pytest.raises(AttributeError):
        JOB.name = "other"  # ty: ignore[invalid-assignment]


# -- T16-26: from_enum -----------------------------------------------------------


class Lifetime(enum.IntEnum):
    ONCE = 10
    JOB = 20
    REQUEST = 30
    APP = 40


CARRIERS = {
    "ONCE": Carrier.NONE,
    "JOB": Carrier.NODE,
    "REQUEST": Carrier.NODE,
    "APP": Carrier.CONTAINER,
}


def test_t16_26_an_int_enum_keeps_its_ranks_and_lower_cases_its_names() -> None:
    ladder = ScopeSet.from_enum(Lifetime, carriers=CARRIERS)
    assert ladder.names == ("once", "job", "request", "app")
    assert [lv.rank for lv in ladder] == [10, 20, 30, 40]
    assert [lv.carrier for lv in ladder] == [
        Carrier.NONE,
        Carrier.NODE,
        Carrier.NODE,
        Carrier.CONTAINER,
    ]
    assert ladder.default is ladder["app"]
    assert ladder.default_node is ladder["job"]


def test_t16_26_the_members_are_aliases_so_no_lookup_is_needed() -> None:
    ladder = ScopeSet.from_enum(Lifetime, carriers=CARRIERS)
    for member in Lifetime:
        assert ladder.resolve(member) is ladder[member.name.lower()]


def test_t16_26_a_plain_enum_ranks_by_definition_order() -> None:
    class Plain(enum.Enum):
        FIRST = "x"
        SECOND = "y"
        THIRD = "z"

    ladder = ScopeSet.from_enum(
        Plain,
        carriers={"FIRST": Carrier.NONE, "SECOND": Carrier.NODE, "THIRD": Carrier.CONTAINER},
    )
    assert [(lv.name, lv.rank) for lv in ladder] == [("first", 0), ("second", 1), ("third", 2)]
    assert ladder.resolve(Plain.SECOND) is ladder["second"]


def test_t16_26_an_enum_with_integer_values_ranks_by_value() -> None:
    class Valued(enum.Enum):
        LOW = 5
        HIGH = 50

    ladder = ScopeSet.from_enum(Valued, carriers=lambda m: Carrier.CONTAINER)
    assert [lv.rank for lv in ladder] == [5, 50]


def test_t16_26_a_callable_supplies_the_carriers() -> None:
    ladder = ScopeSet.from_enum(
        Lifetime, carriers=lambda m: Carrier.CONTAINER if m is Lifetime.APP else Carrier.NODE
    )
    assert ladder["once"].carrier is Carrier.NODE
    assert ladder["app"].carrier is Carrier.CONTAINER


def test_t16_26_a_missing_carrier_is_invalid_and_names_the_member() -> None:
    with pytest.raises(LifecycleConfigError) as caught:
        ScopeSet.from_enum(Lifetime, carriers={"APP": Carrier.CONTAINER})
    assert caught.value.detail["reason"] == "invalid_ladder"
    assert "Lifetime.ONCE" in str(caught.value.detail["problem"])


def test_t16_26_the_default_may_be_named() -> None:
    ladder = ScopeSet.from_enum(Lifetime, carriers=CARRIERS, default="job")
    assert ladder.default is ladder["job"]


def test_t16_26_two_enums_alias_into_one_ladder_independently() -> None:
    """A foreign ``IntEnum`` with the same values is a different alias key."""

    class Twin(enum.IntEnum):
        JOB = 20

    ladder = ScopeSet.from_enum(Lifetime, carriers=CARRIERS)
    assert Twin.JOB == Lifetime.JOB  # equal as ints
    with pytest.raises(LifecycleConfigError):
        ladder.resolve(Twin.JOB)  # ...and still not the same scope


# -- T16-28: duck-typed scopes ---------------------------------------------------


@dataclass(frozen=True)
class Mine:
    name: str
    rank: int
    carrier: Carrier


class Pair(NamedTuple):
    name: str
    rank: int
    carrier: Carrier


def test_t16_28_a_frozen_dataclass_and_a_named_tuple_are_levels() -> None:
    mine = Mine("unit", 1, Carrier.NODE)
    pair = Pair("batch", 2, Carrier.CONTAINER)
    assert isinstance(mine, ScopeLike)
    assert isinstance(pair, ScopeLike)
    ladder = ScopeSet(mine, pair)
    assert ladder["unit"] is mine
    assert ladder[pair] is pair
    assert ladder.default is pair
    assert ladder.default_node is mine


def test_t16_28_an_int_enum_that_grew_the_three_attributes_is_a_level() -> None:
    class Grown(enum.IntEnum):
        LOW = 1
        HIGH = 2

        @property
        def rank(self) -> int:
            return int(self)

        @property
        def carrier(self) -> Carrier:
            return Carrier.NODE if self is Grown.LOW else Carrier.CONTAINER

    ladder = ScopeSet(Grown.LOW, Grown.HIGH)
    assert ladder.resolve(Grown.HIGH) is Grown.HIGH
    assert ladder.names == ("LOW", "HIGH")  # the enum's own name, used as it is
