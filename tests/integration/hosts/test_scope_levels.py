"""T16-35: host adapters open a *configured* level, never a literal ``"request"`` (PRD 16 §5.11.5).

PRD 09 §5.2 makes the adapter own the scope's lifetime; PRD 16 makes the *level*
the application's decision. Every adapter under ``examples/apps/`` reaches the
container through ``_host.HostUnit``, whose ``open()`` is the single call that
opens a scope, and which reads the level from its argument or from configuration
(``_host.LEVEL_ENV``). The static half proves no adapter spells a level; the
runtime half proves the configured level is the one opened, on the default ladder
and on a custom one.

Nothing here imports a host framework, so nothing skips.
"""

from __future__ import annotations

import ast
import asyncio
import importlib.util
import pathlib
import sys
from typing import Any

import pytest

from lauren_di import (
    Carrier,
    LifecycleConfigError,
    Scope,
    ScopeDef,
    ScopeSet,
    injectable,
    pre_destruct,
)

pytestmark = pytest.mark.integration

ROOT = pathlib.Path(__file__).resolve().parents[3]
EXAMPLES = ROOT / "examples"
APPS = EXAMPLES / "apps"

if str(APPS) not in sys.path:
    sys.path.append(str(APPS))

import _host  # noqa: E402  (the shared reference adapter)


def adapter_sources() -> list[pathlib.Path]:
    """Every adapter module, the shared ``_host.py`` and the reference host; not the tests."""
    found = [
        path
        for path in sorted(APPS.rglob("*.py"))
        if "tests" not in path.relative_to(APPS).parts and path.name != "conftest.py"
    ]
    return [*found, EXAMPLES / "host_unit_of_work.py"]


def test_the_corpus_is_the_sixteen_apps_plus_the_shared_modules() -> None:
    names = {path.relative_to(EXAMPLES).as_posix() for path in adapter_sources()}
    assert "apps/_host.py" in names and "host_unit_of_work.py" in names
    assert len([n for n in names if n.endswith("_di.py")]) >= 16


def test_t16_35_no_adapter_spells_a_level_name() -> None:
    """No string constant ``"request"`` anywhere an adapter could pass one to ``scope()``."""
    offences = []
    for path in adapter_sources():
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Constant) and node.value == "request":
                offences.append(f"{path.relative_to(EXAMPLES)}:{node.lineno}")
    assert offences == []


def test_t16_35_only_the_shared_unit_opens_a_scope_and_it_passes_a_level() -> None:
    """``container.scope(...)`` is called in exactly two places, both with ``level=``."""
    callers: dict[str, list[ast.Call]] = {}
    for path in adapter_sources():
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "scope"
                and any(kw.arg == "values" for kw in node.keywords)
            ):
                callers.setdefault(path.name, []).append(node)
    assert set(callers) == {"_host.py", "host_unit_of_work.py"}
    for name, calls in callers.items():
        for call in calls:
            level = next((kw for kw in call.keywords if kw.arg == "level"), None)
            assert level is not None, f"{name}:{call.lineno} opens a scope with no level="
            assert not isinstance(level.value, ast.Constant), (
                f"{name}:{call.lineno} hard-codes its level"
            )


def test_t16_35_every_framework_adapter_goes_through_the_shared_unit() -> None:
    """No adapter opens a scope itself, so none can name a level the ladder lacks."""
    for path in adapter_sources():
        if path.name in {"_host.py", "host_unit_of_work.py"} or not path.name.endswith("_di.py"):
            continue
        source = path.read_text(encoding="utf-8")
        assert "HostUnit" in source, f"{path.name} does not use the shared HostUnit"
        assert ".scope(" not in source.replace("request.scope(", ""), (
            f"{path.name} opens a scope directly instead of through HostUnit"
        )


# -- the runtime half ----------------------------------------------------------


LADDER = ScopeSet(
    ScopeDef("transient", 0, Carrier.NONE),
    ScopeDef("job", 1, Carrier.NODE),
    ScopeDef("request", 2, Carrier.NODE),
    ScopeDef("app", 3, Carrier.CONTAINER),
)


async def open_unit(container: Any, **kwargs: Any) -> tuple[str, str | None]:
    """Open one ``HostUnit`` and return the level it opened and the level it asked for."""
    unit = _host.HostUnit(container, **kwargs)
    scope = await unit.open()
    try:
        return scope.level.name, getattr(unit, "_level", None)
    finally:
        await unit.close()


def test_t16_35_the_default_is_the_ladders_narrowest_node_level(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(_host.LEVEL_ENV, raising=False)
    assert asyncio.run(open_unit(_host.build_container())) == ("request", None)
    assert asyncio.run(open_unit(_host.build_container(scopes=LADDER))) == ("job", None)


def test_t16_35_the_configured_level_is_the_one_opened(monkeypatch: pytest.MonkeyPatch) -> None:
    container = _host.build_container(scopes=LADDER)
    monkeypatch.setenv(_host.LEVEL_ENV, "request")
    assert asyncio.run(open_unit(container)) == ("request", "request")
    monkeypatch.setenv(_host.LEVEL_ENV, "job")
    assert asyncio.run(open_unit(container)) == ("job", "job")


def test_t16_35_an_explicit_level_beats_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(_host.LEVEL_ENV, "request")
    container = _host.build_container(scopes=LADDER)
    assert asyncio.run(open_unit(container, level="job")) == ("job", "job")


def test_t16_35_a_level_the_ladder_lacks_fails_when_the_unit_opens(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(_host.LEVEL_ENV, "request")  # the default ladder has one; this one will not
    only_job = ScopeSet(ScopeDef("job", 1, Carrier.NODE), ScopeDef("app", 2, Carrier.CONTAINER))
    with pytest.raises(LifecycleConfigError) as caught:
        asyncio.run(open_unit(_host.build_container(scopes=only_job)))
    assert caught.value.detail["reason"] == "unknown_scope"
    assert caught.value.detail["known"] == ["job", "app"]


def test_t16_35_a_unit_on_a_custom_ladder_caches_and_tears_down_at_its_level(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(_host.LEVEL_ENV, raising=False)
    log: list[str] = []

    @injectable(scope=LADDER["job"])
    class Work:
        @pre_destruct
        def done(self) -> None:
            log.append("done")

    container = _host.build_container(scopes=LADDER)
    container.register(Work)

    async def serve() -> None:
        unit = _host.HostUnit(container)
        scope = await unit.open()
        assert await scope.resolve(Work) is await scope.resolve(Work)
        assert log == []
        await unit.close()

    asyncio.run(serve())
    assert log == ["done"]


def test_t16_35_the_default_ladder_is_still_what_an_unconfigured_adapter_gets() -> None:
    assert _host.build_container().scopes.default_node is Scope.REQUEST


def test_t16_35_the_reference_host_takes_its_level_from_its_adapter() -> None:
    spec = importlib.util.spec_from_file_location(
        "reference_host_for_levels", EXAMPLES / "host_unit_of_work.py"
    )
    assert spec and spec.loader
    reference = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reference)
    reference.EVENTS.clear()

    async def serve(adapter: Any) -> str:
        await adapter.start()
        async with adapter.unit({reference.REQUEST: {}}) as scope:
            name = str(scope.level.name)
        await adapter.stop()
        return name

    assert asyncio.run(serve(reference.build())) == "request"
    assert reference.HostAdapter(reference.build().container, level="request").level == "request"
