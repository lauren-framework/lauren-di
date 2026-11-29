"""T16-25: the container's behaviour, run unchanged under three ladders (PRD 16 §5.11).

Every test takes the ``kit`` fixture and is executed three times: on the default
``Scope`` ladder, on a four-level ``ScopeDef`` ladder whose names are not
``request`` / ``singleton`` / ``transient``, and on a ladder ``from_enum`` built
from an application enum with sparse ranks that never imports ``Scope``. A
behaviour that holds only on the default ladder is, by definition, a constraint
``Scope`` imposes, and fails here (D-82).

Deliberately *no* ``from __future__ import annotations``: the providers below are
defined inside a function so each run closes over its own kit, and the container
resolves ``__init__`` annotations as real objects.
"""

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
    injectable,
    post_construct,
    pre_destruct,
    use_factory,
)
from scope_kits import KITS, Kit

pytestmark = pytest.mark.integration


@pytest.fixture(params=KITS, ids=lambda k: k.id)
def kit(request: pytest.FixtureRequest) -> Kit:
    kit: Kit = request.param
    return kit


class World:
    """One kit's providers and an event log shared by all of them."""

    def __init__(self, kit: Kit) -> None:
        log: list[str] = []
        self.log = log
        self.kit = kit

        @injectable(scope=kit.container)
        class Shared:
            def __init__(self) -> None:
                log.append("shared+")

            @pre_destruct
            def stop(self) -> None:
                log.append("shared-")

        @injectable(scope=kit.node)
        class Unit:
            def __init__(self) -> None:
                log.append("unit+")

            @pre_destruct
            def stop(self) -> None:
                log.append("unit-")

        @injectable(scope=kit.node)
        class Repo:
            def __init__(self, unit: Unit, shared: Shared) -> None:
                self.unit = unit
                self.shared = shared

        @injectable(scope=kit.untracked)
        class Fleeting:
            def __init__(self, shared: Shared) -> None:
                self.shared = shared
                log.append("fleeting+")

            @pre_destruct
            def stop(self) -> None:  # pragma: no cover - never tracked, never run
                log.append("fleeting-")

        self.Shared = Shared
        self.Unit = Unit
        self.Repo = Repo
        self.Fleeting = Fleeting

    def container(self, **kwargs: Any) -> DIContainer:
        built = DIContainer(scopes=self.kit.ladder, **kwargs)
        for cls in (self.Shared, self.Unit, self.Repo, self.Fleeting):
            built.register(cls)
        return built


@pytest.fixture()
def world(kit: Kit) -> World:
    return World(kit)


# -- registration -------------------------------------------------------------


def test_register_canonicalises_every_spelling(kit: Kit, world: World) -> None:
    """``Provider.scope`` is the ladder's own level, whatever the user wrote."""
    built = world.container()
    for cls, spelled in (
        (world.Shared, kit.container),
        (world.Unit, kit.node),
        (world.Fleeting, kit.untracked),
    ):
        provider = built.get_provider(cls)
        assert provider.scope is kit.ladder.resolve(spelled)
        assert provider.scope.name == kit.name_of(spelled)


def test_an_undeclared_scope_is_the_ladders_default(kit: Kit) -> None:
    @injectable()
    class Plain:
        pass

    built = DIContainer(scopes=kit.ladder)
    provider = built.register(Plain)
    assert provider.scope is kit.ladder.default
    assert provider.scope.carrier is Carrier.CONTAINER


def test_value_instance_and_alias_live_at_the_container_level(kit: Kit) -> None:
    class Thing:
        pass

    built = DIContainer(scopes=kit.ladder)
    value_row = built.register_value("V", 1)
    instance_row = built.register_instance("I", Thing())
    alias_row = built.register_alias("A", "V")
    for row in (value_row, instance_row, alias_row):
        assert row.scope is kit.ladder.container_level
    built.compile()
    assert alias_row.scope is value_row.scope


# -- carriers -----------------------------------------------------------------


def test_container_level_is_shared_and_torn_down_once(world: World) -> None:
    async def scenario() -> None:
        built = world.container()
        async with built.scope() as first, built.scope() as second:
            a = await first.resolve(world.Shared)
            b = await second.resolve(world.Shared)
            assert a is b
        assert "shared-" not in world.log  # closing a node never tears the container's down
        await built.shutdown()
        assert world.log.count("shared+") == 1
        assert world.log.count("shared-") == 1

    run(scenario())


def test_node_level_is_cached_per_node_and_torn_down_by_its_close(world: World) -> None:
    async def scenario() -> None:
        built = world.container()
        async with built.scope() as first:
            one = await first.resolve(world.Unit)
            assert await first.resolve(world.Unit) is one
            async with built.scope() as second:
                other = await second.resolve(world.Unit)
                assert other is not one
            assert world.log.count("unit-") == 1  # `second` closed, `first` still open
        assert world.log.count("unit-") == 2
        assert world.log.count("unit+") == 2

    run(scenario())


def test_untracked_level_is_never_cached_or_torn_down(world: World) -> None:
    async def scenario() -> None:
        built = world.container()
        async with built.scope() as scope:
            a = await scope.resolve(world.Fleeting)
            b = await scope.resolve(world.Fleeting)
            assert a is not b
        assert "fleeting-" not in world.log
        assert world.log.count("fleeting+") == 2

    run(scenario())


def test_a_generator_provider_needs_a_tracked_level(kit: Kit) -> None:
    def gen() -> object:  # pragma: no cover - refused before it ever runs
        yield 1

    built = DIContainer(scopes=kit.ladder)
    with pytest.raises(LifecycleConfigError, match="cannot use"):
        built.register_factory("G", gen, scope=kit.untracked)
    built.register_factory("G", gen, scope=kit.node)  # a tracked level is fine


def test_startup_constructs_only_container_level_providers(kit: Kit) -> None:
    built_log: list[str] = []

    @injectable(scope=kit.container)
    class Boot:
        @post_construct
        def up(self) -> None:
            built_log.append("up")

    @injectable(scope=kit.node)
    class Late:
        @post_construct
        def up(self) -> None:  # pragma: no cover - must not run at startup
            built_log.append("late")

    built = DIContainer(scopes=kit.ladder)
    built.register(Boot)
    built.register(Late)
    run(built.startup())
    assert built_log == ["up"]


def test_shutdown_tears_down_in_reverse_creation_order(kit: Kit) -> None:
    order: list[str] = []

    @injectable(scope=kit.container)
    class First:
        @pre_destruct
        def stop(self) -> None:
            order.append("first")

    @injectable(scope=kit.container)
    class Second:
        def __init__(self, first: First) -> None:
            self.first = first

        @pre_destruct
        def stop(self) -> None:
            order.append("second")

    built = DIContainer(scopes=kit.ladder)
    built.register(First)
    built.register(Second)

    async def scenario() -> None:
        await built.startup()
        await built.shutdown()

    run(scenario())
    assert order == ["second", "first"]


# -- narrowing ----------------------------------------------------------------


def test_a_wider_consumer_of_a_narrower_provider_is_rejected_with_names(
    kit: Kit, world: World
) -> None:
    @injectable(scope=kit.container)
    class Greedy:
        def __init__(self, unit: Any) -> None:
            self.unit = unit

        __init__.__annotations__["unit"] = world.Unit  # the token, which a type form cannot name

    built = DIContainer(scopes=kit.ladder)
    built.register(world.Unit)
    built.register(Greedy)
    with pytest.raises(DIScopeViolationError) as caught:
        built.compile()
    detail = caught.value.detail
    assert detail["dependent_scope"] == kit.name_of(kit.container)
    assert detail["dependency_scope"] == kit.name_of(kit.node)
    assert kit.name_of(kit.node) in caught.value.message
    assert kit.name_of(kit.container).capitalize() in caught.value.message


def test_a_container_consumer_of_an_untracked_provider_is_rejected(kit: Kit, world: World) -> None:
    @injectable(scope=kit.container)
    class Holder:
        def __init__(self, fleeting: Any) -> None:
            self.fleeting = fleeting

        __init__.__annotations__["fleeting"] = world.Fleeting

    built = DIContainer(scopes=kit.ladder)
    built.register(world.Shared)
    built.register(world.Fleeting)
    built.register(Holder)
    with pytest.raises(DIScopeViolationError):
        built.compile()


def test_narrower_consumers_of_wider_providers_compile(world: World) -> None:
    world.container().compile()  # Repo(node) -> Unit(node), Shared(container); Fleeting -> Shared


# -- the scope tree -----------------------------------------------------------


def test_scope_opens_at_the_narrowest_node_level(kit: Kit, world: World) -> None:
    built = world.container()
    assert built.scope().level is kit.ladder.default_node
    assert built.scope().level is kit.ladder.resolve(kit.node)
    assert built.scope(level=kit.name_of(kit.node)).level is kit.ladder.resolve(kit.node)


def test_an_unnamed_child_inherits_and_nests_to_any_depth(kit: Kit, world: World) -> None:
    async def scenario() -> None:
        built = world.container()
        async with built.scope() as root:
            unit = await root.resolve(world.Unit)
            node = root
            for _ in range(6):
                node = node.scope()
                assert node.level is root.level
                assert await node.resolve(world.Unit) is unit  # read-through to the owner
            assert node.depth == 7

    run(scenario())


def test_a_child_close_leaves_its_parents_instances(world: World) -> None:
    async def scenario() -> None:
        built = world.container()
        async with built.scope() as root:
            await root.resolve(world.Unit)
            child = root.scope()
            await child.close()
            assert world.log.count("unit-") == 0
            assert (await root.resolve(world.Unit)) is not None

    run(scenario())


def test_level_must_be_a_node_level(kit: Kit) -> None:
    built = DIContainer(scopes=kit.ladder)
    for refused in (kit.container, kit.untracked):
        with pytest.raises(LifecycleConfigError) as caught:
            built.scope(level=refused)
        assert caught.value.detail["reason"] == "level_not_node"
        assert caught.value.detail["level"] == kit.name_of(refused)


def test_an_unknown_level_is_unknown_scope(kit: Kit) -> None:
    with pytest.raises(LifecycleConfigError) as caught:
        DIContainer(scopes=kit.ladder).scope(level="nonexistent")
    assert caught.value.detail["reason"] == "unknown_scope"
    assert caught.value.detail["known"] == list(kit.ladder.names)


def test_max_scope_depth_still_backstops_a_valid_order(kit: Kit) -> None:
    built = DIContainer(scopes=kit.ladder, max_scope_depth=2)
    child = built.scope().scope()
    with pytest.raises(LifecycleViolationError) as caught:
        child.scope()
    assert caught.value.detail["reason"] == "depth_exceeded"


# -- overrides ----------------------------------------------------------------


def test_an_override_may_narrow_but_not_widen(kit: Kit, world: World) -> None:
    class Stub:
        pass

    narrowed = OverridePlan(
        {
            world.Unit: ProviderOverride(
                token=world.Unit, kind="class", use_class=Stub, scope=kit.untracked
            )
        }
    )
    built = DIContainer(scopes=kit.ladder, overrides=narrowed)
    row = built.register(world.Unit)
    assert row.scope is kit.ladder.resolve(kit.untracked)

    widened = OverridePlan(
        {
            world.Unit: ProviderOverride(
                token=world.Unit, kind="class", use_class=Stub, scope=kit.container
            )
        }
    )
    with pytest.raises(OverrideError) as caught:
        DIContainer(scopes=kit.ladder, overrides=widened).register(world.Unit)
    assert caught.value.detail["reason"] == "scope_widen"
    hint = caught.value.detail["hint"]
    assert kit.name_of(kit.node) in hint
    assert kit.name_of(kit.container) in hint


def test_a_value_override_is_seeded_only_at_a_container_level(kit: Kit, world: World) -> None:
    plan = OverridePlan(
        {world.Shared: ProviderOverride(token=world.Shared, kind="value", value="seeded")}
    )
    built = DIContainer(scopes=kit.ladder, overrides=plan)
    built.register(world.Shared)
    assert built.singletons()[world.Shared] == "seeded"

    node_plan = OverridePlan(
        {world.Unit: ProviderOverride(token=world.Unit, kind="value", value="node-valued")}
    )
    node_built = DIContainer(scopes=kit.ladder, overrides=node_plan)
    node_built.register(world.Unit)
    assert world.Unit not in node_built.singletons()


# -- custom providers ---------------------------------------------------------


def test_register_custom_honours_a_ladder_level(kit: Kit) -> None:
    class Thing:
        pass

    async def scenario() -> None:
        built = DIContainer(scopes=kit.ladder)
        built.register_custom(use_factory(provide="T", factory=Thing, scope=kit.node))
        built.register_custom(use_factory(provide="D", factory=Thing))  # the ladder default
        assert built.get_provider("T").scope is kit.ladder.resolve(kit.node)
        assert built.get_provider("D").scope is kit.ladder.default
        async with built.scope() as scope:
            assert await scope.resolve("T") is await scope.resolve("T")

    run(scenario())


# -- strict mode and rendering ------------------------------------------------


def test_strict_mode_refuses_a_node_provider_outside_a_scope_and_names_its_level(
    kit: Kit, world: World
) -> None:
    built = world.container(strict_request_scope=True)
    with pytest.raises(DIScopeViolationError) as caught:
        run(built.resolve(world.Unit))
    assert caught.value.detail["reason"] == "no_active_scope"
    assert kit.name_of(kit.node) in caught.value.message


def test_every_scope_renders_through_its_name(kit: Kit) -> None:
    for level in kit.ladder:
        assert isinstance(level.name, str)
        assert str(level) == level.name
        assert repr(kit.ladder).count(level.name) >= 1


def test_the_unknown_scope_error_lists_the_ladder(kit: Kit) -> None:
    class Elsewhere:
        name = "elsewhere"
        rank = 99
        carrier = Carrier.NODE

    @injectable(scope=Elsewhere())
    class Orphan:
        pass

    with pytest.raises(LifecycleConfigError) as caught:
        DIContainer(scopes=kit.ladder).register(Orphan)
    assert caught.value.detail["reason"] == "unknown_scope"
    assert caught.value.detail["scope"] == "elsewhere"
    assert caught.value.detail["known"] == list(kit.ladder.names)
