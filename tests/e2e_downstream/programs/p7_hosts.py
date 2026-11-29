"""PERSONA: someone writing a tiny host by hand: an ASGI-style app and a CLI, stdlib only.

Both open ``container.scope(level=<configured>)`` per unit of work on the *application's*
ladder, never a hard-coded ``"request"``. A second container with a different ladder
lives in the same process and must neither see nor disturb the first.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any

from lauren_di import (
    Carrier,
    DIContainer,
    LifecycleConfigError,
    ScopeDef,
    ScopeSet,
    Token,
    injectable,
    pre_destruct,
)

# -- the application's ladder and providers ---------------------------------------------

WEB = ScopeSet(
    ScopeDef("transient", 0, Carrier.NONE),
    ScopeDef("handler", 1, Carrier.NODE),
    ScopeDef("exchange", 2, Carrier.NODE),
    ScopeDef("process", 3, Carrier.CONTAINER),
)

PATH = Token("path")
LOG: list[str] = []


@injectable(scope=WEB["process"])
class Greeter:
    def __init__(self) -> None:
        LOG.append("greeter built")

    def greet(self, who: str) -> str:
        return f"hello {who}"


@injectable(scope=WEB["exchange"])
class Exchange:
    def __init__(self, greeter: Greeter) -> None:
        self.greeter = greeter

    @pre_destruct
    def finished(self) -> None:
        LOG.append("exchange finished")


def build(scopes: ScopeSet) -> DIContainer:
    container = DIContainer(scopes=scopes, value_tokens=(PATH,))
    container.register(Greeter)
    container.register(Exchange)
    return container


# -- ASGI-style host ----------------------------------------------------------------------

Send = Callable[[MutableMapping[str, Any]], Awaitable[None]]


class DIMiddleware:
    """Opens one scope per HTTP connection at the configured level and closes it last."""

    def __init__(self, app: Any, container: DIContainer, *, level: str) -> None:
        self.app, self.container, self.level = app, container, level

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Send) -> None:
        async with self.container.scope(level=self.level, values={PATH: scope["path"]}) as unit:
            scope["di"] = unit
            await self.app(scope, receive, send)


async def app(scope: dict[str, Any], receive: Any, send: Send) -> None:
    exchange = await scope["di"].resolve(Exchange)
    body = exchange.greeter.greet(scope["path"].strip("/") or "world").encode()
    await send({"type": "http.response.start", "status": 200})
    await send({"type": "http.response.body", "body": body})


async def call(asgi: Any, path: str) -> bytes:
    sent: list[MutableMapping[str, Any]] = []

    async def send(message: MutableMapping[str, Any]) -> None:
        sent.append(message)

    await asgi({"type": "http", "path": path}, None, send)
    return bytes(sent[-1]["body"])


# -- CLI-style host -----------------------------------------------------------------------


async def cli(container: DIContainer, argv: list[str], *, level: str) -> str:
    async with container.scope(level=level, values={PATH: argv[0]}) as unit:
        exchange = await unit.resolve(Exchange)
        return exchange.greeter.greet(argv[0])


async def main() -> dict[str, object]:
    LOG.clear()
    report: dict[str, object] = {}
    container = build(WEB)
    await container.startup()
    asgi = DIMiddleware(app, container, level="exchange")
    bodies = await asyncio.gather(*(call(asgi, f"/user{i}") for i in range(5)))
    report["asgi_bodies"] = sorted(b.decode() for b in bodies)
    report["asgi_exchanges_finished"] = LOG.count("exchange finished")
    report["greeter_built_once"] = LOG.count("greeter built")
    report["cli"] = await cli(container, ["ops"], level="exchange")
    report["cli_finished"] = LOG.count("exchange finished")

    # A level the application's ladder does not have fails when the unit opens.
    try:
        await call(DIMiddleware(app, container, level="request"), "/x")
    except LifecycleConfigError as error:
        report["wrong_level_reason"] = error.detail["reason"]
        report["wrong_level_known"] = error.detail["known"]

    # Two containers, two ladders, one process: no interference.
    other = ScopeSet(ScopeDef("task", 1, Carrier.NODE), ScopeDef("world", 2, Carrier.CONTAINER))

    @injectable(scope=other["world"])
    class Other:
        pass

    second = DIContainer(scopes=other)
    second.register(Other)
    async with second.scope(level="task") as task, container.scope(level="exchange") as unit:
        report["levels_isolated"] = [task.level.name, unit.level.name]
        report["other_singleton"] = await task.resolve(Other) is await second.resolve(Other)
    try:
        second.scope(level="exchange")
    except LifecycleConfigError as error:
        report["cross_ladder"] = error.detail["reason"]
    try:
        container.register(Other)
    except LifecycleConfigError as error:
        report["cross_register"] = error.detail["reason"]
    await container.shutdown()
    return report


def run() -> dict[str, object]:
    return asyncio.run(main())


if __name__ == "__main__":
    print(json.dumps(run()))
