"""PRD 16: a downstream ladder, end to end (T16-05 … T16-32).

The conformance suite (``test_scope_conformance.py``) proves the *same* behaviour
holds on three ladders. This file covers what only a ladder with **several node
levels** can show: where a new instance is cached (Reading B, §5.7), the order
check, aliases and the §1.2 leak.

No ``from __future__ import annotations``: providers are defined next to the
tests that use them and the container resolves ``__init__`` annotations as objects.
"""

import enum
import logging
from typing import Any

import pytest

from helpers import run
from lauren_di import (
    Carrier,
    DIContainer,
    DIScopeViolationError,
    LifecycleConfigError,
    LifecycleViolationError,
    OverrideError,
    OverridePlan,
    ProviderOverride,
    Scope,
    ScopeDef,
    ScopeSet,
    injectable,
    pre_destruct,
    use_factory,
)

pytestmark = pytest.mark.integration

TRANSIENT = ScopeDef("transient", 0, Carrier.NONE)
TRANSACTION = ScopeDef("transaction", 1, Carrier.NODE)
JOB = ScopeDef("job", 2, Carrier.NODE)
REQUEST = ScopeDef("request", 3, Carrier.NODE)
APP = ScopeDef("app", 4, Carrier.CONTAINER)

#: The PRD §5.3 ladder: ``app > request > job > transaction``, narrowest first.
APP_SCOPES = ScopeSet(TRANSIENT, TRANSACTION, JOB, REQUEST, APP)


def ladder_container(**kwargs: Any) -> DIContainer:
    return DIContainer(scopes=APP_SCOPES, **kwargs)  # type: ignore[arg-type]


def torn_down(log: list[str], name: str) -> int:
    return log.count(name)


# -- T16-05 / T16-06 / T16-07 / T16-08: every registration surface ---------------


def test_t16_05_a_custom_member_in_injectable_is_cached_at_its_node() -> None:
    @injectable(scope=APP_SCOPES["job"])
    class UnitOfWork:
        pass

    async def scenario() -> None:
        built = ladder_container()
        built.register(UnitOfWork)
        async with built.scope(level="job") as job:
            a = await job.resolve(UnitOfWork)
            assert await job.resolve(UnitOfWork) is a
            async with job.scope(level="transaction") as tx:
                assert await tx.resolve(UnitOfWork) is a  # read-through: owned by `job`
        async with built.scope(level="job") as other:
            assert await other.resolve(UnitOfWork) is not a

    run(scenario())


def test_t16_06_a_custom_member_in_register_scope_is_the_same() -> None:
    class Plain:
        pass

    built = ladder_container()
    row = built.register_class("P", Plain, scope=JOB)
    assert row.scope is JOB
    factory_row = built.register_factory("F", Plain, scope="request")  # ty: ignore[invalid-argument-type]  # a name works too
    assert factory_row.scope is REQUEST

    async def scenario() -> None:
        async with built.scope(level="request") as request:
            assert await request.resolve("F") is await request.resolve("F")

    run(scenario())


def test_t16_07_a_custom_member_in_register_custom_is_cached_and_an_untracked_one_refused() -> None:
    class Thing:
        pass

    def gen() -> object:  # pragma: no cover - refused before it runs
        yield 1

    built = ladder_container()
    built.register_custom(use_factory(provide="job-thing", factory=Thing, scope=JOB))

    async def scenario() -> None:
        async with built.scope(level="job") as job:
            assert await job.resolve("job-thing") is await job.resolve("job-thing")

    run(scenario())
    with pytest.raises(LifecycleConfigError, match="cannot use the transient scope"):
        built.register_custom(use_factory(provide="g", factory=gen, scope=TRANSIENT))


def test_t16_08_a_custom_member_in_an_override_plan_narrows_but_never_widens() -> None:
    @injectable(scope=APP_SCOPES["request"])
    class Handler:
        pass

    class Stub:
        pass

    def plan(scope: ScopeDef) -> OverridePlan:
        return OverridePlan(
            {Handler: ProviderOverride(token=Handler, kind="class", use_class=Stub, scope=scope)}
        )

    assert ladder_container(overrides=plan(JOB)).register(Handler).scope is JOB
    with pytest.raises(OverrideError) as caught:
        ladder_container(overrides=plan(APP)).register(Handler)
    assert caught.value.detail["reason"] == "scope_widen"
    assert caught.value.detail["hint"] == "request cannot be widened to app"


def test_t16_08_an_override_scope_outside_the_ladder_is_unknown_scope() -> None:
    @injectable(scope=APP_SCOPES["request"])
    class Handler:
        pass

    plan = OverridePlan(
        {Handler: ProviderOverride(token=Handler, kind="value", value=1, scope=Scope.REQUEST)}
    )
    # ``Scope.REQUEST`` is (name="request", rank=1); the ladder's request has rank 3.
    with pytest.raises(LifecycleConfigError) as caught:
        ladder_container(overrides=plan).register(Handler)
    assert caught.value.detail["reason"] == "unknown_scope"


# -- T16-10: a node level is torn down by its own close --------------------------


def test_t16_10_a_node_levels_instance_is_torn_down_when_that_node_closes() -> None:
    log: list[str] = []

    @injectable(scope=APP_SCOPES["job"])
    class Connection:
        @pre_destruct
        def close(self) -> None:
            log.append("job-conn")

    async def scenario() -> None:
        built = ladder_container()
        built.register(Connection)
        async with built.scope(level="request") as request:
            async with request.scope(level="job") as job:
                await job.resolve(Connection)
                assert log == []
            assert log == ["job-conn"]
        assert log == ["job-conn"]

    run(scenario())


# -- T16-11 / T16-12: the §1.2 leak is an error ----------------------------------


class AppScope(enum.IntEnum):
    """§1.2's foreign enum: accepted by ``compile()`` and cached nowhere, before PRD 16."""

    APP = 3
    JOB = 2


def test_t16_11_a_foreign_int_enum_member_raises_unknown_scope_never_a_transient() -> None:
    @injectable(scope=AppScope.APP)
    class Leaky:
        pass

    with pytest.raises(LifecycleConfigError) as caught:
        DIContainer().register(Leaky)
    assert caught.value.detail["reason"] == "unknown_scope"
    assert caught.value.detail["known"] == ["transient", "request", "singleton"]
    assert "known: transient, request, singleton" in caught.value.message


def test_t16_12_the_section_1_2_program_raises_instead_of_leaking() -> None:
    constructs: list[str] = []
    teardowns: list[str] = []

    @injectable(scope=AppScope.APP)
    class Leaky:
        def __init__(self) -> None:
            constructs.append("construct")

        @pre_destruct
        def stop(self) -> None:  # pragma: no cover - the registration is refused first
            teardowns.append("teardown")

    built = DIContainer()
    with pytest.raises(LifecycleConfigError):
        built.register(Leaky)
    assert constructs == [] and teardowns == []  # was: 4 constructs, 0 teardowns


def test_t16_12_the_same_enum_is_a_ladder_once_the_application_says_so() -> None:
    """The remedy: declare the ladder, and the enum member is cached and torn down."""
    log: list[str] = []

    @injectable(scope=AppScope.JOB)
    class Held:
        @pre_destruct
        def stop(self) -> None:
            log.append("stop")

    ladder = ScopeSet.from_enum(AppScope, carriers={"APP": Carrier.CONTAINER, "JOB": Carrier.NODE})

    async def scenario() -> None:
        built = DIContainer(scopes=ladder)
        built.register(Held)
        async with built.scope() as scope:
            assert await scope.resolve(Held) is await scope.resolve(Held)
        assert log == ["stop"]

    run(scenario())


# -- T16-13 … T16-16: the tree names its levels ----------------------------------


def test_t16_13_a_named_level_is_a_ladder_member() -> None:
    built = ladder_container()
    request = built.scope(level="request")
    job = request.scope(level=JOB)
    tx = job.scope(level="transaction")
    assert (request.level, job.level, tx.level) == (REQUEST, JOB, TRANSACTION)
    assert [n.depth for n in (request, job, tx)] == [1, 2, 3]
    assert built.scopes is APP_SCOPES


def test_t16_14_a_level_that_is_not_narrower_is_refused_before_anything_is_built() -> None:
    built_log: list[str] = []

    @injectable(scope=APP_SCOPES["request"])
    class Heavy:
        def __init__(self) -> None:
            built_log.append("built")

    built = ladder_container()
    built.register(Heavy)
    job = built.scope(level="job")
    for refused in ("request", "job", REQUEST, JOB):
        with pytest.raises(LifecycleConfigError) as caught:
            job.scope(level=refused)
        assert caught.value.detail == {
            "reason": "level_order",
            "parent_level": "job",
            "level": getattr(refused, "name", refused),
        }
    assert built_log == []
    assert job.child_scopes() == ()


def test_t16_14_a_narrower_level_is_accepted_at_any_depth() -> None:
    job = ladder_container().scope(level="request").scope(level="job")
    assert job.scope(level="transaction").level is TRANSACTION


def test_t16_15_scope_with_no_level_is_the_default_ladders_request() -> None:
    built = DIContainer()
    assert built.scope().level is Scope.REQUEST
    assert built.scope().scope().scope().level is Scope.REQUEST


def test_t16_15_a_ladder_with_no_node_level_cannot_open_a_scope() -> None:
    only_container = DIContainer(scopes=ScopeSet(APP))
    with pytest.raises(LifecycleConfigError) as caught:
        only_container.scope()
    assert caught.value.detail["reason"] == "level_not_node"


def test_t16_16_the_depth_cap_still_fires_for_a_valid_order_repeated() -> None:
    built = ladder_container(max_scope_depth=3)
    deepest = built.scope(level="request").scope().scope()  # same level, three deep
    with pytest.raises(LifecycleViolationError) as caught:
        deepest.scope()
    assert caught.value.detail["reason"] == "depth_exceeded"
    # ...and a *valid* narrower level does not escape the cap either.
    with pytest.raises(LifecycleViolationError):
        deepest.scope(level="job")


# -- T16-17 / T16-18: error paths render through the protocol --------------------


def test_t16_17_the_section_1_4_graph_raises_a_scope_violation_not_attribute_error() -> None:
    @injectable(scope=APP_SCOPES["job"])
    class Narrow:
        pass

    @injectable(scope=APP_SCOPES["request"])
    class Wide:
        def __init__(self, narrow: Narrow) -> None:
            self.narrow = narrow

    built = ladder_container()
    built.register(Narrow)
    built.register(Wide)
    with pytest.raises(DIScopeViolationError) as caught:
        built.compile()
    assert caught.value.detail["dependent_scope"] == "request"
    assert caught.value.detail["dependency_scope"] == "job"
    assert not isinstance(caught.value, AttributeError)
    assert "Request" in caught.value.message and "job-scoped" in caught.value.message


def test_t16_18_rendering_is_the_name_in_messages_details_and_logs(
    caplog: pytest.LogCaptureFixture,
) -> None:
    @injectable(scope=APP_SCOPES["job"])
    class Orphaned:
        pass

    built = ladder_container()
    built.register(Orphaned)
    with caplog.at_level(logging.WARNING, logger="lauren_di"):
        run(built.resolve(Orphaned))  # a node level outside any scope: lax mode warns
    assert "job-scoped" in caplog.text
    assert "Scope." not in caplog.text and "<" not in caplog.text
    for level in APP_SCOPES:
        assert str(level) == level.name
    assert str(Scope.REQUEST) == "request"
    assert f"{Scope.SINGLETON}" == "singleton"


def test_t16_18_no_detail_value_is_an_enum_member() -> None:
    @injectable(scope=APP_SCOPES["job"])
    class Narrow:
        pass

    @injectable(scope=APP_SCOPES["request"])
    class Wide:
        def __init__(self, narrow: Narrow) -> None:
            self.narrow = narrow

    built = ladder_container()
    built.register(Narrow)
    built.register(Wide)
    with pytest.raises(DIScopeViolationError) as caught:
        built.compile()
    assert all(type(v) is str for v in caught.value.detail.values())


# -- T16-19 / T16-20: which node caches a new instance (§5.7) ---------------------


def test_t16_19_reading_a_on_the_default_ladder_and_b_agree() -> None:
    """An instance first touched at a same-level child dies with the child (PRD 15 §6.7)."""
    log: list[str] = []

    @injectable(scope=Scope.REQUEST)
    class Session:
        @pre_destruct
        def close(self) -> None:
            log.append("closed")

    async def scenario() -> None:
        built = DIContainer()
        built.register(Session)
        async with built.scope() as root:
            child = root.scope()
            inner = child.scope()
            touched = await inner.resolve(Session)
            await inner.close()
            assert log == ["closed"]  # owned by `inner`: it died with the node that asked
            rebuilt = await root.resolve(Session)
            assert rebuilt is not touched  # the root had to build a second one

    run(scenario())


def test_t16_19_a_parent_first_touch_is_shared_down_the_chain() -> None:
    @injectable(scope=Scope.REQUEST)
    class Session:
        pass

    async def scenario() -> None:
        built = DIContainer()
        built.register(Session)
        async with built.scope() as root:
            first = await root.resolve(Session)
            assert await root.scope().scope().resolve(Session) is first

    run(scenario())


def test_t16_20_reading_b_one_instance_owned_by_the_declared_level() -> None:
    log: list[str] = []

    @injectable(scope=APP_SCOPES["request"])
    class Session:
        @pre_destruct
        def close(self) -> None:
            log.append("session-closed")

    async def scenario() -> None:
        built = ladder_container()
        built.register(Session)
        async with built.scope(level="request") as request:
            job = request.scope(level="job")
            tx = job.scope(level="transaction")
            first = await tx.resolve(Session)  # first touched at the narrowest node
            assert await job.resolve(Session) is first
            assert await request.resolve(Session) is first
            await tx.close()
            await job.close()
            assert log == []  # close(transaction), close(job) tear down nothing of `request`'s
            assert await request.resolve(Session) is first
        assert log == ["session-closed"]

    run(scenario())


def test_t16_20_a_provider_whose_level_is_not_open_raises_level_not_open() -> None:
    @injectable(scope=APP_SCOPES["job"])
    class UnitOfWork:
        pass

    async def scenario() -> None:
        built = ladder_container()
        built.register(UnitOfWork)
        async with built.scope(level="request") as request:
            with pytest.raises(LifecycleViolationError) as caught:
                await request.resolve(UnitOfWork)
        detail = caught.value.detail
        assert detail["reason"] == "level_not_open"
        assert detail["provider_level"] == "job"
        assert detail["open_levels"] == ["request"]

    run(scenario())


def test_t16_20_an_embedders_own_dict_still_owns_every_level() -> None:
    @injectable(scope=APP_SCOPES["job"])
    class UnitOfWork:
        pass

    built = ladder_container()
    built.register(UnitOfWork)
    cache: dict[object, object] = {}
    first = run(built.resolve(UnitOfWork, request_cache=cache))
    assert cache == {UnitOfWork: first}
    assert run(built.resolve(UnitOfWork, request_cache=cache)) is first


# -- T16-22: strict mode on a ladder with no `request` member --------------------


def test_t16_22_strict_mode_applies_to_a_node_level_and_names_it() -> None:
    @injectable(scope=APP_SCOPES["job"])
    class Job:
        pass

    @injectable(scope=APP_SCOPES["transaction"])
    class Tx:
        pass

    built = ladder_container(strict_request_scope=True)
    built.register(Job)
    built.register(Tx)
    for token, level in ((Job, "job"), (Tx, "transaction")):
        with pytest.raises(DIScopeViolationError) as caught:
            run(built.resolve(token))
        assert caught.value.detail["level"] == level
        assert f"{level}-scoped" in caught.value.message


# -- T16-23: one ladder per container --------------------------------------------


def test_t16_23_each_container_validates_against_its_own_ladder() -> None:
    @injectable(scope=APP_SCOPES["job"])
    class Job:
        pass

    ladder_container().register(Job)  # known here
    with pytest.raises(LifecycleConfigError) as caught:
        DIContainer().register(Job)  # the default ladder has no `job`
    assert caught.value.detail["reason"] == "unknown_scope"
    other = ScopeSet(ScopeDef("task", 1, Carrier.NODE), ScopeDef("world", 2, Carrier.CONTAINER))
    with pytest.raises(LifecycleConfigError):
        DIContainer(scopes=other).register(Job)


def test_t16_23_a_container_has_exactly_one_ladder() -> None:
    with pytest.raises(LifecycleConfigError) as caught:
        DIContainer(scopes=[APP_SCOPES, ScopeSet(ScopeDef("x", 9, Carrier.CONTAINER))])  # ty: ignore[invalid-argument-type]
    assert caught.value.detail["reason"] == "invalid_ladder"


# -- T16-24: seeding follows the carrier -----------------------------------------


def test_t16_24_every_container_level_is_seeded_like_a_singleton() -> None:
    wide = ScopeSet(TRANSIENT, JOB, ScopeDef("site", 5, Carrier.CONTAINER), APP)

    @injectable(scope=wide["site"])
    class Site:
        pass

    @injectable(scope=wide["app"])
    class Whole:
        pass

    plan = OverridePlan(
        {
            Site: ProviderOverride(token=Site, kind="value", value="s"),
            Whole: ProviderOverride(token=Whole, kind="value", value="w"),
        }
    )
    built = DIContainer(scopes=wide, overrides=plan)
    built.register(Site)
    built.register(Whole)
    assert built.singletons() == {Site: "s", Whole: "w"}


# -- T16-29: no hard-wired vocabulary --------------------------------------------


def test_t16_29_a_ladder_with_no_builtin_names_compiles_caches_and_renders() -> None:
    names = {"batch", "shard", "fleet"}
    ladder = ScopeSet(
        ScopeDef("batch", 1, Carrier.NONE),
        ScopeDef("shard", 2, Carrier.NODE),
        ScopeDef("fleet", 3, Carrier.CONTAINER),
    )
    assert set(ladder.names) == names
    assert names.isdisjoint({"request", "singleton", "transient"})

    @injectable(scope=ladder["shard"])
    class Shard:
        pass

    @injectable(scope=ladder["fleet"])
    class Fleet:
        def __init__(self, shard: Shard) -> None:  # container -> node: refused
            self.shard = shard

    built = DIContainer(scopes=ladder, strict_request_scope=True)
    built.register(Shard)
    built.register(Fleet)
    with pytest.raises(DIScopeViolationError) as caught:
        built.compile()
    assert caught.value.detail["dependent_scope"] == "fleet"
    with pytest.raises(DIScopeViolationError) as strict:
        run(built.resolve(Shard))
    assert "shard-scoped" in strict.value.message


# -- T16-30 / T16-31: a library's own scope type ---------------------------------


class DbScope(enum.Enum):
    CONNECTION = "connection"
    STATEMENT = "statement"
    SAVEPOINT = "savepoint"


class HttpScope(enum.Enum):
    EXCHANGE = "exchange"


def test_t16_30_a_library_enum_registers_through_an_alias() -> None:
    @injectable(scope=DbScope.CONNECTION)
    class ConnectionPool:
        pass

    ladder = ScopeSet(
        ScopeDef("transient", 0, Carrier.NONE),
        ScopeDef("request", 1, Carrier.NODE),
        ScopeDef("app", 2, Carrier.CONTAINER),
        aliases={DbScope.CONNECTION: "request", DbScope.STATEMENT: "transient"},
    )
    built = DIContainer(scopes=ladder)
    row = built.register(ConnectionPool)
    assert row.scope is ladder["request"]  # canonicalised: the ladder's own level
    assert injectable_scope(ConnectionPool) is DbScope.CONNECTION  # the decorator stored it as is


def injectable_scope(target: type) -> object:
    from lauren_di import injectable_meta

    meta = injectable_meta(target)
    assert meta is not None
    return meta.scope


def test_t16_30_an_unmapped_member_is_unknown_scope_and_names_the_aliases_held() -> None:
    @injectable(scope=DbScope.SAVEPOINT)
    class Savepoint:
        pass

    ladder = ScopeSet(
        ScopeDef("request", 1, Carrier.NODE),
        ScopeDef("app", 2, Carrier.CONTAINER),
        aliases={DbScope.CONNECTION: "request"},
    )
    with pytest.raises(LifecycleConfigError) as caught:
        DIContainer(scopes=ladder).register(Savepoint)
    detail = caught.value.detail
    assert detail["reason"] == "unknown_scope"
    assert detail["aliases"] == ["DbScope.CONNECTION"]
    assert detail["known"] == ["request", "app"]
    assert "aliases held: DbScope.CONNECTION" in caught.value.message


def test_t16_31_two_libraries_with_two_scope_types_coexist_in_one_container() -> None:
    @injectable(scope=DbScope.CONNECTION)
    class Pool:
        pass

    @injectable(scope=HttpScope.EXCHANGE)
    class Exchange:
        pass

    ladder = ScopeSet(
        ScopeDef("request", 1, Carrier.NODE),
        ScopeDef("job", 2, Carrier.NODE),
        ScopeDef("app", 3, Carrier.CONTAINER),
        aliases={DbScope.CONNECTION: "job", HttpScope.EXCHANGE: "request"},
    )
    built = DIContainer(scopes=ladder)
    pool = built.register(Pool)
    exchange = built.register(Exchange)
    assert (pool.scope.name, exchange.scope.name) == ("job", "request")

    async def scenario() -> None:
        async with built.scope(level="job") as job:
            assert await job.resolve(Pool) is await job.resolve(Pool)
            with pytest.raises(LifecycleViolationError):  # `request` is not open under a root job
                await job.resolve(Exchange)

    run(scenario())


def test_t16_31_an_alias_bridges_by_equality_not_by_a_shared_base_class() -> None:
    ladder = ScopeSet(
        ScopeDef("run", 1, Carrier.NODE),
        ScopeDef("world", 2, Carrier.CONTAINER),
        aliases={"short-lived": "run", ("tuple", "key"): "world"},
    )
    assert ladder.resolve("short-lived") is ladder["run"]
    assert ladder.resolve(("tuple", "key")) is ladder["world"]


# -- T16-32: level= must be a node level -----------------------------------------


def test_t16_32_a_container_level_cannot_be_opened() -> None:
    built = ladder_container()
    with pytest.raises(LifecycleConfigError) as caught:
        built.scope(level="app")
    assert caught.value.detail == {
        "reason": "level_not_node",
        "level": "app",
        "carrier": "container",
    }
    with pytest.raises(LifecycleConfigError) as untracked:
        built.scope(level="transient")
    assert untracked.value.detail["carrier"] == "none"
    with pytest.raises(LifecycleConfigError):
        built.scope(level="request").scope(level="app")


def test_t16_32_an_omitted_child_level_inherits_and_nests_to_any_depth() -> None:
    root = ladder_container().scope(level="job")
    node = root
    for _ in range(25):
        node = node.scope()
        assert node.level is JOB
    assert node.depth == 26


def test_t16_32_the_default_ladders_nesting_is_unchanged() -> None:
    node = DIContainer().scope()
    for _ in range(10):
        node = node.scope()
    assert node.level is Scope.REQUEST and node.depth == 11


# -- the decorator's default and a ladder's own default --------------------------


def test_a_bare_injectable_takes_the_ladders_default_not_the_default_ladders() -> None:
    @injectable()
    class Plain:
        pass

    ladder = ScopeSet(TRANSIENT, JOB, APP, default="job")
    assert DIContainer(scopes=ladder).register(Plain).scope is JOB
    assert DIContainer().register(Plain).scope is Scope.SINGLETON


def test_an_explicit_default_ladder_member_on_a_ladder_that_lacks_it_is_unknown() -> None:
    @injectable(scope=Scope.SINGLETON)
    class Explicit:
        pass

    with pytest.raises(LifecycleConfigError) as caught:
        ladder_container().register(Explicit)
    assert caught.value.detail["reason"] == "unknown_scope"
    assert caught.value.detail["scope"] == "singleton"


def test_a_scope_with_the_same_name_and_rank_resolves_across_equal_ladders() -> None:
    @injectable(scope=Scope.REQUEST)
    class Handler:
        pass

    twin = ScopeSet(
        ScopeDef("transient", 0, Carrier.NONE),
        ScopeDef("request", 1, Carrier.NODE),
        ScopeDef("singleton", 2, Carrier.CONTAINER),
    )
    assert DIContainer(scopes=twin).register(Handler).scope is twin["request"]
