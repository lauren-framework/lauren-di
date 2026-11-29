"""Many tasks, one container, a custom ladder (T16-41).

A service opens a request node and a job node per task. Instances must be isolated per
node, the container-level object built once, nothing may leak between tasks, and every
node must tear down exactly once, including when its task is cancelled or a provider
raises. Synchronisation is by events and counters, never by sleeping.
"""

from __future__ import annotations

import asyncio
import itertools
from collections import Counter
from typing import Any

import pytest

from lauren_di import (
    Carrier,
    DIContainer,
    ScopeDef,
    ScopeSet,
    Token,
    injectable,
    pre_destruct,
)

pytestmark = pytest.mark.downstream

LADDER = ScopeSet(
    ScopeDef("transient", 0, Carrier.NONE),
    ScopeDef("job", 1, Carrier.NODE),
    ScopeDef("request", 2, Carrier.NODE),
    ScopeDef("app", 3, Carrier.CONTAINER),
)
TASKS = 40
TASK_ID = Token("task_id")


class Ledger:
    """Counts constructions and teardowns per instance, the way a real service would log."""

    def __init__(self) -> None:
        self.built: Counter[str] = Counter()
        self.closed: Counter[int] = Counter()
        self.serials = itertools.count()  # ids can be recycled; serials cannot


def world(ledger: Ledger) -> tuple[DIContainer, dict[str, Any]]:
    @injectable(scope=LADDER["app"])
    class App:
        def __init__(self) -> None:
            self.serial = next(ledger.serials)
            ledger.built["app"] += 1

        @pre_destruct
        def stop(self) -> None:
            ledger.closed[self.serial] += 1

    @injectable(scope=LADDER["request"])
    class Req:
        def __init__(self, app: App) -> None:
            self.app = app
            self.serial = next(ledger.serials)
            ledger.built["request"] += 1

        @pre_destruct
        def close(self) -> None:
            ledger.closed[self.serial] += 1

    @injectable(scope=LADDER["job"])
    class Job:
        def __init__(self, req: Req) -> None:
            self.req = req
            self.serial = next(ledger.serials)
            ledger.built["job"] += 1

        @pre_destruct
        def close(self) -> None:
            ledger.closed[self.serial] += 1

    @injectable(scope=LADDER["job"])
    class Flaky:
        def __init__(self, req: Req) -> None:
            ledger.built["flaky"] += 1
            raise RuntimeError("provider blew up")

    container = DIContainer(scopes=LADDER)
    for provider in (App, Req, Job, Flaky):
        container.register(provider)
    return container, {"App": App, "Req": Req, "Job": Job, "Flaky": Flaky}


def test_t16_41_many_tasks_get_isolated_nodes_and_one_shared_app_object() -> None:
    ledger = Ledger()
    container, kinds = world(ledger)
    seen: list[tuple[object, object, object]] = []
    arrived = 0
    everyone_here = asyncio.Event()

    async def one_task() -> None:
        nonlocal arrived
        async with (
            container.scope(level="request") as request,
            request.scope(level="job") as job,
        ):
            jb = await job.resolve(kinds["Job"])
            assert jb is await job.resolve(kinds["Job"])
            assert jb.req is await request.resolve(kinds["Req"])
            seen.append((jb, jb.req, jb.req.app))
            arrived += 1
            if arrived == TASKS:  # every node is open at the same time
                everyone_here.set()
            await everyone_here.wait()

    async def main() -> None:
        await container.startup()
        await asyncio.gather(*(one_task() for _ in range(TASKS)))
        await container.shutdown()

    asyncio.run(main())
    jobs, requests, apps = zip(*seen, strict=True)
    assert len({id(x) for x in jobs}) == TASKS  # one job object per node, none shared
    assert len({id(x) for x in requests}) == TASKS
    assert len({id(x) for x in apps}) == 1  # the app-level object is one instance
    assert ledger.built == Counter(app=1, request=TASKS, job=TASKS)
    assert all(count == 1 for count in ledger.closed.values())
    assert len(ledger.closed) == 2 * TASKS + 1  # every node's objects plus the app object


def test_t16_41_a_cancelled_task_still_tears_its_nodes_down_exactly_once() -> None:
    ledger = Ledger()
    container, kinds = world(ledger)
    entered = 0
    all_entered = asyncio.Event()
    forever = asyncio.Event()  # never set: the task is parked until it is cancelled

    async def parked() -> None:
        nonlocal entered
        async with (
            container.scope(level="request") as request,
            request.scope(level="job") as job,
        ):
            await job.resolve(kinds["Job"])
            entered += 1
            if entered == TASKS:
                all_entered.set()
            await forever.wait()

    async def main() -> list[object]:
        await container.startup()
        tasks = [asyncio.create_task(parked()) for _ in range(TASKS)]
        await all_entered.wait()
        assert not any(ledger.closed.values())  # nothing torn down while the nodes are open
        for task in tasks:
            task.cancel()
        outcomes = await asyncio.gather(*tasks, return_exceptions=True)
        await container.shutdown()
        return list(outcomes)

    outcomes = asyncio.run(main())
    assert all(isinstance(o, asyncio.CancelledError) for o in outcomes)
    assert ledger.built == Counter(app=1, request=TASKS, job=TASKS)
    assert all(count == 1 for count in ledger.closed.values())
    assert len(ledger.closed) == 2 * TASKS + 1


def test_t16_41_a_provider_that_raises_does_not_strand_what_was_built_before_it() -> None:
    ledger = Ledger()
    container, kinds = world(ledger)
    failures: list[BaseException] = []

    async def one_task(index: int) -> None:
        async with (
            container.scope(level="request") as request,
            request.scope(level="job") as job,
        ):
            await job.resolve(kinds["Job"])  # built before the failure
            if index % 2 == 0:
                try:
                    await job.resolve(kinds["Flaky"])
                except RuntimeError as error:
                    failures.append(error)
                    raise

    async def main() -> list[object]:
        await container.startup()
        outcomes = await asyncio.gather(
            *(one_task(i) for i in range(TASKS)), return_exceptions=True
        )
        await container.shutdown()
        return list(outcomes)

    outcomes = asyncio.run(main())
    raised = [o for o in outcomes if isinstance(o, RuntimeError)]
    assert len(raised) == len(failures) == TASKS // 2
    assert all(str(o) == "provider blew up" for o in raised)
    assert ledger.built["flaky"] == TASKS // 2
    assert ledger.built == Counter(app=1, request=TASKS, job=TASKS, flaky=TASKS // 2)
    assert all(count == 1 for count in ledger.closed.values())  # failed or not, closed once
    assert len(ledger.closed) == 2 * TASKS + 1


def test_t16_41_values_seeded_per_node_never_leak_between_tasks() -> None:
    seen: dict[int, str] = {}
    start = asyncio.Event()
    all_open = asyncio.Event()
    opened: list[int] = []

    @injectable(scope=LADDER["request"])
    class Who:
        def __init__(self, task_id: int) -> None:
            self.task_id = task_id

    container = DIContainer(scopes=LADDER, value_tokens=(int,))
    container.register(Who)

    async def one_task(index: int) -> None:
        await start.wait()  # release all tasks at once
        async with container.scope(level="request", values={int: index}) as request:
            seen[index] = str((await request.resolve(Who)).task_id)
            opened.append(index)
            if len(opened) == TASKS:
                all_open.set()
            await all_open.wait()  # every node is open at once
            assert (await request.resolve(Who)).task_id == index

    async def main() -> None:
        tasks = [asyncio.create_task(one_task(i)) for i in range(TASKS)]
        start.set()
        await asyncio.gather(*tasks)

    asyncio.run(main())
    assert seen == {i: str(i) for i in range(TASKS)}
