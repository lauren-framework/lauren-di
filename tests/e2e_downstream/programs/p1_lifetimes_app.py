"""PERSONA: an application team with its own lifetime enum, who never imports `Scope`.

They already have ``Lifetime(IntEnum)`` with sparse ranks and want request -> job ->
transaction nesting, cached instances, read-through, deterministic teardown order, a
generator provider that cleans up, and host values seeded into the scope. Everything
here is the public API only: ``from lauren_di import ...``.
"""

from __future__ import annotations

import asyncio
import enum
import json
from collections.abc import AsyncIterator
from typing import Annotated

from lauren_di import (
    Carrier,
    DIContainer,
    Inject,
    ScopeSet,
    Token,
    injectable,
    pre_destruct,
    use_factory,
)


class Lifetime(enum.IntEnum):
    ONCE = 10
    TRANSACTION = 15
    JOB = 20
    REQUEST = 30
    APP = 40


LADDER = ScopeSet.from_enum(
    Lifetime,
    carriers={
        "ONCE": Carrier.NONE,
        "TRANSACTION": Carrier.NODE,
        "JOB": Carrier.NODE,
        "REQUEST": Carrier.NODE,
        "APP": Carrier.CONTAINER,
    },
)

USER = Token("user")
EVENTS: list[str] = []


@injectable(scope=Lifetime.APP)
class Settings:
    def __init__(self) -> None:
        EVENTS.append("settings built")

    @pre_destruct
    def stop(self) -> None:
        EVENTS.append("settings stopped")


@injectable(scope=Lifetime.REQUEST)
class Session:
    def __init__(self, settings: Settings, user: Annotated[str, Inject(USER)]) -> None:
        self.settings = settings
        self.user = user
        EVENTS.append(f"session built for {user}")

    @pre_destruct
    def close(self) -> None:
        EVENTS.append("session closed")


@injectable(scope=Lifetime.JOB)
class UnitOfWork:
    def __init__(self, session: Session) -> None:
        self.session = session
        EVENTS.append("uow built")

    @pre_destruct
    def close(self) -> None:
        EVENTS.append("uow closed")


@injectable(scope=Lifetime.TRANSACTION)
class Tx:
    def __init__(self, uow: UnitOfWork) -> None:
        self.uow = uow
        EVENTS.append("tx built")

    @pre_destruct
    def close(self) -> None:
        EVENTS.append("tx closed")


@injectable(scope=Lifetime.ONCE)
class Stamp:
    def __init__(self, settings: Settings) -> None:
        EVENTS.append("stamp built")


class Connection:
    pass


async def open_connection() -> AsyncIterator[Connection]:
    EVENTS.append("connection opened")
    try:
        yield Connection()
    finally:
        EVENTS.append("connection closed")


async def main() -> dict[str, object]:
    container = DIContainer(scopes=LADDER, value_tokens=(USER,))
    for provider in (Settings, Session, UnitOfWork, Tx, Stamp):
        container.register(provider)
    container.register_custom(
        use_factory(provide=Connection, factory=open_connection, scope=Lifetime.REQUEST)
    )
    container.compile()
    await container.startup()

    report: dict[str, object] = {}
    async with container.scope(level=Lifetime.REQUEST, values={USER: "alice"}) as request:
        async with request.scope(level="job") as job:
            async with job.scope(level=Lifetime.TRANSACTION) as tx_node:
                tx = await tx_node.resolve(Tx)
                report["levels"] = [request.level.name, job.level.name, tx_node.level.name]
                report["tx_is_cached"] = tx is await tx_node.resolve(Tx)
                report["read_through_uow"] = tx.uow is await job.resolve(UnitOfWork)
                report["read_through_session"] = tx.uow.session is await request.resolve(Session)
                report["user_seeded"] = tx.uow.session.user
                report["untracked_is_fresh"] = (await tx_node.resolve(Stamp)) is not (
                    await tx_node.resolve(Stamp)
                )
                conn = await request.resolve(Connection)
                report["connection_shared"] = conn is await tx_node.resolve(Connection)
            report["after_tx"] = list(EVENTS)
        report["after_job"] = list(EVENTS)
    report["after_request"] = list(EVENTS)
    await container.shutdown()
    report["final"] = list(EVENTS)
    return report


def run() -> dict[str, object]:
    EVENTS.clear()
    return asyncio.run(main())


if __name__ == "__main__":
    print(json.dumps(run()))
