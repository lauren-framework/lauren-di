"""PERSONA: a team whose scope type is a frozen dataclass (and one that uses a NamedTuple).

Neither type inherits from, or imports, anything in ``lauren_di`` except ``Carrier``.
The structural protocol is the whole contract: ``name``, ``rank``, ``carrier``.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from typing import NamedTuple

from lauren_di import Carrier, DIContainer, ScopeLike, ScopeSet, injectable, pre_destruct


@dataclass(frozen=True)
class Lifetime:
    name: str
    rank: int
    carrier: Carrier


class TuplePhase(NamedTuple):
    name: str
    rank: int
    carrier: Carrier


EPHEMERAL = Lifetime("ephemeral", 0, Carrier.NONE)
UNIT = Lifetime("unit", 5, Carrier.NODE)
SESSION = Lifetime("session", 9, Carrier.NODE)
WORLD = Lifetime("world", 99, Carrier.CONTAINER)

LOG: list[str] = []


@injectable(scope=WORLD)
class Config:
    pass


@injectable(scope=SESSION)
class Login:
    def __init__(self, config: Config) -> None:
        self.config = config

    @pre_destruct
    def bye(self) -> None:
        LOG.append("login closed")


@injectable(scope=UNIT)
class Work:
    def __init__(self, login: Login) -> None:
        self.login = login

    @pre_destruct
    def done(self) -> None:
        LOG.append("work closed")


@injectable(scope=EPHEMERAL)
class Tick:
    pass


# The same idea with a NamedTuple ladder.
LOW = TuplePhase("low", 1, Carrier.NODE)
HIGH = TuplePhase("high", 2, Carrier.CONTAINER)


@injectable(scope=LOW)
class Chunk:
    pass


async def main() -> dict[str, object]:
    LOG.clear()
    report: dict[str, object] = {}
    report["all_scope_like"] = all(
        isinstance(s, ScopeLike) for s in (EPHEMERAL, UNIT, SESSION, WORLD, LOW)
    )
    ladder = ScopeSet(EPHEMERAL, UNIT, SESSION, WORLD)
    report["ladder"] = [(lv.name, lv.rank) for lv in ladder]
    report["default"] = ladder.default.name
    container = DIContainer(scopes=ladder)
    for provider in (Config, Login, Work, Tick):
        container.register(provider)
    container.compile()
    async with container.scope(level="session") as session:
        async with session.scope(level=UNIT) as unit:
            work = await unit.resolve(Work)
            report["work_cached"] = work is await unit.resolve(Work)
            report["login_from_session"] = work.login is await session.resolve(Login)
            report["config_shared"] = work.login.config is await container.resolve(Config)
            report["tick_fresh"] = await unit.resolve(Tick) is not await unit.resolve(Tick)
            report["level_object"] = unit.level is UNIT
        report["after_unit"] = list(LOG)
    report["after_session"] = list(LOG)

    tuple_ladder = ScopeSet(LOW, HIGH)
    tuple_container = DIContainer(scopes=tuple_ladder)
    tuple_container.register(Chunk)
    async with tuple_container.scope() as node:
        report["tuple_level"] = node.level.name
        report["tuple_chunk_cached"] = await node.resolve(Chunk) is await node.resolve(Chunk)
    return report


def run() -> dict[str, object]:
    return asyncio.run(main())


if __name__ == "__main__":
    print(json.dumps(run()))
