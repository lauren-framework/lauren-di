"""PERSONA: an existing v0 user who only ever used Scope.REQUEST / SINGLETON / TRANSIENT.

This is the program as it was written before extensible scopes existed. Its output must
be the same, value for value, and it must keep working without a single edit. The last
part is the user who had (wrongly) used an unrelated ``IntEnum`` as a scope: that used to
leak silently and now fails loudly at registration.
"""

from __future__ import annotations

import asyncio
import enum
import json
import logging

from lauren_di import (
    DIContainer,
    DIError,
    DIScopeViolationError,
    LifecycleConfigError,
    LifecycleViolationError,
    Scope,
    injectable,
    injectable_meta,
    pre_destruct,
)

LOG: list[str] = []


@injectable()
class Config:
    pass


@injectable(scope=Scope.SINGLETON)
class Pool:
    def __init__(self, config: Config) -> None:
        self.config = config

    @pre_destruct
    def stop(self) -> None:
        LOG.append("pool stopped")


@injectable(scope=Scope.REQUEST)
class Session:
    def __init__(self, pool: Pool) -> None:
        self.pool = pool

    @pre_destruct
    def close(self) -> None:
        LOG.append("session closed")


@injectable(scope=Scope.TRANSIENT)
class Clock:
    pass


@injectable(scope=Scope.SINGLETON)
class Greedy:
    def __init__(self, session: Session) -> None:  # singleton -> request: wrong direction
        self.session = session


class LegacyScope(enum.IntEnum):  # what some v0 programs did: an unrelated enum
    APP = 3


@injectable(scope=LegacyScope.APP)
class Legacy:
    pass


async def main() -> dict[str, object]:
    LOG.clear()
    report: dict[str, object] = {}
    report["numbers"] = [int(Scope.TRANSIENT), int(Scope.REQUEST), int(Scope.SINGLETON)]
    report["equals_ints"] = Scope.REQUEST == 1 and Scope.SINGLETON == 2
    report["sorted"] = [s.name for s in sorted([Scope.SINGLETON, Scope.TRANSIENT, Scope.REQUEST])]
    report["json"] = json.loads(json.dumps({"scope": Scope.REQUEST}))
    report["label"] = [s.label for s in Scope]
    report["str"] = [str(s) for s in Scope]
    report["repr"] = repr(Scope.REQUEST)
    meta = injectable_meta(Config)
    report["meta_default_is_singleton"] = meta is not None and meta.scope is Scope.SINGLETON

    container = DIContainer()
    for provider in (Config, Pool, Session, Clock):
        container.register(provider)
    container.compile()
    await container.startup()
    async with container.scope() as outer:
        session = await outer.resolve(Session)
        inner = outer.scope().scope()  # nesting to any depth, unnamed children
        report["nesting_read_through"] = await inner.resolve(Session) is session
        report["depth"] = inner.depth
        report["level_is_request"] = inner.level is Scope.REQUEST
        report["clock_transient"] = await outer.resolve(Clock) is not await outer.resolve(Clock)
        report["singleton_shared"] = session.pool is await container.resolve(Pool)
    await container.shutdown()
    report["teardown"] = list(LOG)

    capped = DIContainer(max_scope_depth=2)
    node = capped.scope().scope()
    try:
        node.scope()
    except LifecycleViolationError as error:
        report["depth_cap"] = error.detail["reason"]

    strict = DIContainer(strict_request_scope=True)
    strict.register(Session)
    strict.register(Pool)
    strict.register(Config)
    try:
        await strict.resolve(Session)
    except DIScopeViolationError as error:
        report["strict"] = error.detail["reason"]

    bad = DIContainer()
    bad.register(Pool)
    bad.register(Config)
    bad.register(Session)
    bad.register(Greedy)
    try:
        bad.compile()
    except DIScopeViolationError as error:
        report["narrowing"] = [error.detail["dependent_scope"], error.detail["dependency_scope"]]

    logging.getLogger("lauren_di").setLevel(logging.CRITICAL)
    try:
        DIContainer().register(Legacy)
    except DIError as error:
        report["legacy_error"] = type(error).__name__
        report["legacy_reason"] = (
            error.detail["reason"] if isinstance(error, LifecycleConfigError) else None
        )
    return report


def run() -> dict[str, object]:
    return asyncio.run(main())


if __name__ == "__main__":
    print(json.dumps(run()))
