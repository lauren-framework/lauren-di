"""Mistakes a downstream will really make, and what they read when they do (T16-40).

Written as a consumer: public API only, and every failure is caught as ``DIError``, the
single base a real application catches. Each test also asserts the *words* of the
message, because a user fixes the bug from the text, not from the ``reason`` code.
"""

from __future__ import annotations

import asyncio

import pytest

from lauren_di import (
    Carrier,
    DIContainer,
    DIError,
    DIScopeViolationError,
    LifecycleConfigError,
    LifecycleViolationError,
    ScopeDef,
    ScopeSet,
    injectable,
)

pytestmark = pytest.mark.downstream

TRANSIENT = ScopeDef("transient", 0, Carrier.NONE)
JOB = ScopeDef("job", 1, Carrier.NODE)
REQUEST = ScopeDef("request", 2, Carrier.NODE)
APP = ScopeDef("app", 3, Carrier.CONTAINER)
LADDER = ScopeSet(TRANSIENT, JOB, REQUEST, APP)


def test_t16_40_the_wrong_narrowing_direction_names_both_ladder_levels() -> None:
    @injectable(scope=JOB)
    class Narrow:
        pass

    @injectable(scope=REQUEST)
    class Wide:
        def __init__(self, narrow: Narrow) -> None:
            self.narrow = narrow

    container = DIContainer(scopes=LADDER)
    container.register(Narrow)
    container.register(Wide)
    with pytest.raises(DIError) as caught:
        container.compile()
    error = caught.value
    assert isinstance(error, DIScopeViolationError)
    assert str(error) == "Request Wide depends on job-scoped Narrow"
    assert error.detail["dependent_scope"] == "request"
    assert error.detail["dependency_scope"] == "job"


def test_t16_40_opening_a_container_level_says_the_container_owns_it() -> None:
    container = DIContainer(scopes=LADDER)
    with pytest.raises(DIError) as caught:
        container.scope(level="app")
    assert isinstance(caught.value, LifecycleConfigError)
    assert str(caught.value) == (
        "level 'app' is carried by the container, not by a scope node, "
        "so a scope cannot be opened at it"
    )
    assert caught.value.detail == {
        "reason": "level_not_node",
        "level": "app",
        "carrier": "container",
    }


def test_t16_40_a_child_level_that_is_not_narrower_names_parent_and_child() -> None:
    node = DIContainer(scopes=LADDER).scope(level="job")
    with pytest.raises(DIError) as caught:
        node.scope(level="request")
    assert str(caught.value) == "level 'request' is not narrower than its parent 'job'"
    assert caught.value.detail["reason"] == "level_order"
    assert (caught.value.detail["parent_level"], caught.value.detail["level"]) == ("job", "request")


def test_t16_40_a_provider_whose_level_is_not_open_lists_what_is_open() -> None:
    @injectable(scope=JOB)
    class Work:
        pass

    container = DIContainer(scopes=LADDER)
    container.register(Work)

    async def scenario() -> None:
        async with container.scope(level="request") as request:
            await request.resolve(Work)

    with pytest.raises(DIError) as caught:
        asyncio.run(scenario())
    assert isinstance(caught.value, LifecycleViolationError)
    assert str(caught.value) == "Work is job-scoped but no job scope is open (open levels: request)"
    assert caught.value.detail["open_levels"] == ["request"]


def test_t16_40_an_unknown_level_name_lists_the_ladder() -> None:
    with pytest.raises(DIError) as caught:
        DIContainer(scopes=LADDER).scope(level="reqest")  # a typo
    assert "scope 'reqest' is not a level of this container's ladder" in str(caught.value)
    assert "known: transient, job, request, app" in str(caught.value)
    assert "did you mean 'request'?" in str(caught.value)
    assert caught.value.detail["scope"] == "reqest"


@pytest.mark.parametrize(
    ("levels", "words"),
    [
        (
            (ScopeDef("a", 1, Carrier.NODE), ScopeDef("a", 2, Carrier.CONTAINER)),
            "duplicate level name 'a'",
        ),
        ((ScopeDef("a", 1, Carrier.NODE), ScopeDef("b", 1, Carrier.CONTAINER)), "duplicate rank 1"),
        (
            (ScopeDef("a", 1, Carrier.NODE), ScopeDef("b", 2, Carrier.NODE)),
            "at least one Carrier.CONTAINER",
        ),
        ((ScopeDef("a", 1, Carrier.NODE), "not a scope"), "is not a ScopeLike"),
    ],
    ids=["duplicate-name", "duplicate-rank", "no-container-level", "not-scope-like"],
)
def test_t16_40_a_bad_ladder_is_refused_when_it_is_built(
    levels: tuple[object, ...], words: str
) -> None:
    with pytest.raises(DIError) as caught:
        ScopeSet(*levels)  # ty: ignore[invalid-argument-type]
    assert isinstance(caught.value, LifecycleConfigError)
    assert str(caught.value).startswith("invalid scope ladder: ")
    assert words in str(caught.value)
    assert caught.value.detail["reason"] == "invalid_ladder"
    assert words in caught.value.detail["problem"]


def test_t16_40_a_foreign_enum_used_without_a_ladder_is_unknown_not_a_silent_leak() -> None:
    import enum

    class Mine(enum.IntEnum):
        FOREVER = 2  # numerically equal to Scope.SINGLETON, and still not that scope

    @injectable(scope=Mine.FOREVER)
    class Thing:
        pass

    with pytest.raises(DIError) as caught:
        DIContainer().register(Thing)
    assert "scope 'Mine.FOREVER' is not a level of this container's ladder" in str(caught.value)
    assert "known: transient, request, singleton" in str(caught.value)
    assert "aliases={Mine.FOREVER: '<level>'}" in str(caught.value)


def test_t16_40_a_container_given_two_ladders_is_refused() -> None:
    with pytest.raises(DIError) as caught:
        DIContainer(scopes=[LADDER, LADDER])  # ty: ignore[invalid-argument-type]
    assert "a container has exactly one ladder" in str(caught.value)
