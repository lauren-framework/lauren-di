"""PERSONA: an application embedding two third-party libraries, each with its own scope enum.

The libraries (written below as plain code, as they would be in their own packages)
decorate providers with their own enums and have never heard of this application's
ladder. The application decides what those lifetimes mean with ``aliases=``. A
lifetime nobody mapped must fail at *registration*, in words an operator can act on.
"""

from __future__ import annotations

import asyncio
import enum
import json

from lauren_di import (
    Carrier,
    DIContainer,
    DIError,
    LifecycleConfigError,
    ScopeDef,
    ScopeSet,
    injectable,
)

# -- library "dbkit": ships its own scope type and providers -----------------------


class DbScope(enum.Enum):
    CONNECTION = "connection"
    STATEMENT = "statement"
    SAVEPOINT = "savepoint"  # added in a later minor release of dbkit


@injectable(scope=DbScope.CONNECTION)
class ConnectionPool:
    pass


@injectable(scope=DbScope.STATEMENT)
class Cursor:
    def __init__(self, pool: ConnectionPool) -> None:
        self.pool = pool


@injectable(scope=DbScope.SAVEPOINT)
class Savepoint:
    pass


# -- library "httpkit": a different library, a different enum ------------------------


class HttpScope(enum.Enum):
    EXCHANGE = "exchange"


@injectable(scope=HttpScope.EXCHANGE)
class Exchange:
    pass


# -- the application -----------------------------------------------------------------

AppScopes = ScopeSet(
    ScopeDef("transient", 0, Carrier.NONE),
    ScopeDef("job", 1, Carrier.NODE),
    ScopeDef("request", 2, Carrier.NODE),
    ScopeDef("app", 3, Carrier.CONTAINER),
    aliases={
        DbScope.CONNECTION: "job",
        DbScope.STATEMENT: "transient",
        HttpScope.EXCHANGE: "request",
    },
)


async def main() -> dict[str, object]:
    report: dict[str, object] = {}
    container = DIContainer(scopes=AppScopes)
    pool_row = container.register(ConnectionPool)
    cursor_row = container.register(Cursor)
    exchange_row = container.register(Exchange)
    report["mapped_levels"] = [pool_row.scope.name, cursor_row.scope.name, exchange_row.scope.name]
    container.compile()

    async with container.scope(level="request") as request, request.scope(level="job") as job:
        pool = await job.resolve(ConnectionPool)
        report["pool_cached_at_job"] = pool is await job.resolve(ConnectionPool)
        first, second = await job.resolve(Cursor), await job.resolve(Cursor)
        report["cursor_transient"] = first is not second
        report["cursor_shares_pool"] = first.pool is second.pool is pool
        report["exchange_owned_by_request"] = await job.resolve(Exchange) is await request.resolve(
            Exchange
        )

    # An unmapped lifetime: loud, early, actionable.
    try:
        container.register(Savepoint)
    except LifecycleConfigError as error:
        report["unmapped_is_di_error"] = isinstance(error, DIError)
        report["unmapped_reason"] = error.detail["reason"]
        report["unmapped_message"] = str(error)
        report["unmapped_known"] = error.detail["known"]
        report["unmapped_aliases"] = error.detail["aliases"]
        report["unmapped_scope"] = error.detail["scope"]
    return report


def run() -> dict[str, object]:
    return asyncio.run(main())


if __name__ == "__main__":
    print(json.dumps(run()))
