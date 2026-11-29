"""Example 11 — your own scope ladder: ``app > request > job > transaction``.

Scenario
--------
The built-in ``Scope`` has three levels. An application whose lifetimes are
``app > request > job > transaction`` does not need a fourth built-in tier, and
does not subclass anything: it declares a ``ScopeSet`` (a ladder of
``ScopeDef(name, rank, carrier)``) and hands it to the container.

* the **rank** orders the levels, and rises with lifetime: a ``job`` provider may
  depend on a ``request`` provider, never the reverse;
* the **carrier** says where an instance lives: ``CONTAINER`` (one per container),
  ``NODE`` (one per open scope of that level) or ``NONE`` (never cached);
* ``container.scope(level="request")`` opens a node at a named level, and a child
  must be strictly narrower than its parent.

What to look for
----------------
``Session`` is declared at the ``request`` level. It is first touched deep inside a
``transaction``, yet it is built **once** and owned by the ``request`` node: closing
the transaction and the job tears nothing of the request's down. ``Ledger`` is
declared at ``job`` and dies with its job. Opening ``job`` under ``transaction`` is
refused before anything is built.

Run
---
    PYTHONPATH=. python examples/11_custom_scope_ladder.py
"""

from __future__ import annotations

import asyncio

from lauren_di import (
    Carrier,
    DIContainer,
    LifecycleConfigError,
    ScopeDef,
    ScopeSet,
    injectable,
    pre_destruct,
)

#: Narrowest first. Rank rises with lifetime; the ranks need not be contiguous.
LADDER = ScopeSet(
    ScopeDef("transient", 0, Carrier.NONE),
    ScopeDef("transaction", 1, Carrier.NODE),
    ScopeDef("job", 2, Carrier.NODE),
    ScopeDef("request", 3, Carrier.NODE),
    ScopeDef("app", 4, Carrier.CONTAINER),
)

EVENTS: list[str] = []


@injectable(scope=LADDER["app"])
class Settings:
    """One per container."""


@injectable(scope=LADDER["request"])
class Session:
    """One per request node, whichever deeper node asked for it first."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        EVENTS.append("session built")

    @pre_destruct
    def close(self) -> None:
        EVENTS.append("session closed")


@injectable(scope=LADDER["job"])
class Ledger:
    """One per job node; reads the request's ``Session``."""

    def __init__(self, session: Session) -> None:
        self.session = session
        EVENTS.append("ledger built")

    @pre_destruct
    def close(self) -> None:
        EVENTS.append("ledger closed")


async def main() -> None:
    container = DIContainer(scopes=LADDER)
    for provider in (Settings, Session, Ledger):
        container.register(provider)
    container.compile()  # a request provider depending on a job provider would fail here

    async with container.scope(level="request") as request:
        async with request.scope(level="job") as job:
            async with job.scope(level="transaction") as transaction:
                ledger = await transaction.resolve(Ledger)  # Session first built here...
                print(
                    "levels :", request.level.name, ">", job.level.name, ">", transaction.level.name
                )
            print("after the transaction closed:", EVENTS)
            assert "session closed" not in EVENTS  # ...but the request node owns it
            assert ledger.session is await request.resolve(Session)
        print("after the job closed        :", EVENTS)
        assert EVENTS.count("ledger closed") == 1 and "session closed" not in EVENTS

        try:
            request.scope(level="app")  # the container owns `app`; no node can
        except LifecycleConfigError as error:
            print("refused:", error.detail["reason"], "-", error.detail["level"])
        try:
            job_node = request.scope(level="job")
            job_node.scope(level="request")  # wider than its parent
        except LifecycleConfigError as error:
            print(
                "refused:",
                error.detail["reason"],
                "-",
                error.detail["parent_level"],
                "->",
                error.detail["level"],
            )

    print("after the request closed    :", EVENTS)
    assert EVENTS.count("session closed") == 1
    await container.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
