"""Downstream personas run in-process (T16-36 … T16-39, T16-44).

Each test reads the report of a standalone consumer program under ``programs/`` and
asserts what that persona cares about. The programs use only ``from lauren_di import``.
"""

from __future__ import annotations

from typing import Any

import pytest

pytestmark = pytest.mark.downstream


# -- T16-36: an application with its own IntEnum lifetimes ----------------------------


def test_t16_36_an_app_with_its_own_enum_gets_the_full_request_job_transaction_flow(
    in_process: Any,
) -> None:
    report = in_process("p1_lifetimes_app")
    assert report["levels"] == ["request", "job", "transaction"]
    assert report["tx_is_cached"] is True
    assert report["read_through_uow"] is True and report["read_through_session"] is True
    assert report["user_seeded"] == "alice"
    assert report["untracked_is_fresh"] is True
    assert report["connection_shared"] is True


def test_t16_36_teardown_runs_innermost_node_first_and_newest_first_within_a_node(
    in_process: Any,
) -> None:
    report = in_process("p1_lifetimes_app")
    built = ["settings built", "session built for alice", "uow built", "tx built"]
    assert report["after_tx"][: len(built)] == built
    assert report["after_tx"][-1] == "tx closed"
    assert report["after_job"][-1] == "uow closed"
    # The request node tore down the generator provider (created last) before the session.
    assert report["after_request"][-2:] == ["connection closed", "session closed"]
    assert report["final"][-1] == "settings stopped"
    for event in ("tx closed", "uow closed", "session closed", "connection closed"):
        assert report["final"].count(event) == 1


def test_t16_36_the_container_level_singleton_is_built_once_and_stopped_once(
    in_process: Any,
) -> None:
    report = in_process("p1_lifetimes_app")
    assert report["final"].count("settings built") == 1
    assert report["final"].count("settings stopped") == 1


# -- T16-37: libraries with their own scope enums ----------------------------------------


def test_t16_37_a_library_enum_is_mapped_by_the_application(in_process: Any) -> None:
    report = in_process("p2_library_aliases")
    assert report["mapped_levels"] == ["job", "transient", "request"]
    assert report["pool_cached_at_job"] is True
    assert report["cursor_transient"] is True and report["cursor_shares_pool"] is True
    assert report["exchange_owned_by_request"] is True


def test_t16_37_an_unmapped_library_scope_fails_at_registration_in_words_a_user_can_act_on(
    in_process: Any,
) -> None:
    report = in_process("p2_library_aliases")
    assert report["unmapped_is_di_error"] is True
    assert report["unmapped_reason"] == "unknown_scope"
    message = report["unmapped_message"]
    assert "DbScope.SAVEPOINT" in message  # whose member it is, not a bare "SAVEPOINT"
    assert "is not a level of this container's ladder" in message
    assert "known: transient, job, request, app" in message
    assert "aliases held: DbScope.CONNECTION, DbScope.STATEMENT, HttpScope.EXCHANGE" in message
    assert "aliases={DbScope.SAVEPOINT: '<level>'}" in message  # the fix, spelt out
    assert report["unmapped_scope"] == "DbScope.SAVEPOINT"
    assert report["unmapped_known"] == ["transient", "job", "request", "app"]
    assert report["unmapped_aliases"] == [
        "DbScope.CONNECTION",
        "DbScope.STATEMENT",
        "HttpScope.EXCHANGE",
    ]


# -- T16-38: duck-typed scopes ---------------------------------------------------------------


def test_t16_38_a_frozen_dataclass_and_a_named_tuple_are_scopes_end_to_end(
    in_process: Any,
) -> None:
    report = in_process("p3_duck_typed_scopes")
    assert report["all_scope_like"] is True
    assert report["ladder"] == [["ephemeral", 0], ["unit", 5], ["session", 9], ["world", 99]]
    assert report["default"] == "world"
    assert report["work_cached"] and report["login_from_session"] and report["config_shared"]
    assert report["tick_fresh"] is True and report["level_object"] is True
    assert report["after_unit"] == ["work closed"]
    assert report["after_session"] == ["work closed", "login closed"]
    assert report["tuple_level"] == "low" and report["tuple_chunk_cached"] is True


# -- T16-39: a v0 program is unchanged ---------------------------------------------------------


def test_t16_39_a_v0_program_behaves_exactly_as_before(in_process: Any) -> None:
    report = in_process("p4_v0_program")
    assert report["numbers"] == [0, 1, 2] and report["equals_ints"] is True
    assert report["sorted"] == ["transient", "request", "singleton"]
    assert report["json"] == {"scope": 1}
    assert report["label"] == report["str"] == ["transient", "request", "singleton"]
    assert report["repr"] == "<Scope.REQUEST: 1>"
    assert report["meta_default_is_singleton"] is True
    assert report["nesting_read_through"] is True and report["depth"] == 3
    assert report["level_is_request"] is True
    assert report["clock_transient"] is True and report["singleton_shared"] is True
    assert report["teardown"] == ["session closed", "pool stopped"]
    assert report["depth_cap"] == "depth_exceeded"
    assert report["strict"] == "no_active_scope"
    assert report["narrowing"] == ["singleton", "request"]


def test_t16_39_an_old_style_foreign_int_enum_now_fails_loudly(in_process: Any) -> None:
    report = in_process("p4_v0_program")
    assert report["legacy_error"] == "LifecycleConfigError"
    assert report["legacy_reason"] == "unknown_scope"


# -- T16-44: hand-written hosts ----------------------------------------------------------------


def test_t16_44_an_asgi_style_app_and_a_cli_open_a_configured_level_per_unit(
    in_process: Any,
) -> None:
    report = in_process("p7_hosts")
    assert report["asgi_bodies"] == [f"hello user{i}" for i in range(5)]
    assert report["asgi_exchanges_finished"] == 5  # one scope per connection, each closed once
    assert report["greeter_built_once"] == 1
    assert report["cli"] == "hello ops" and report["cli_finished"] == 6


def test_t16_44_a_level_the_ladder_lacks_fails_when_the_unit_opens(in_process: Any) -> None:
    report = in_process("p7_hosts")
    assert report["wrong_level_reason"] == "unknown_scope"
    assert report["wrong_level_known"] == ["transient", "handler", "exchange", "process"]


def test_t16_44_two_containers_with_two_ladders_do_not_interfere(in_process: Any) -> None:
    report = in_process("p7_hosts")
    assert report["levels_isolated"] == ["task", "exchange"]
    assert report["other_singleton"] is True
    assert report["cross_ladder"] == "unknown_scope"
    assert report["cross_register"] == "unknown_scope"
