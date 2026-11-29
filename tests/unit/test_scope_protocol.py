"""The protocol's pinned shape and its static-typing contract (PRD 16 §5.1, D-84).

T16-33 and T16-34. ``ScopeLike`` is a stable public contract of exactly three
attributes: widening it turns every downstream scope type into a breaking change,
so the shape is asserted here and the rule is named in the failure message.
"""

from __future__ import annotations

import pathlib
import subprocess
import sys
from typing import get_type_hints

import pytest

from lauren_di import Carrier, Scope, ScopeDef, ScopeLike

pytestmark = pytest.mark.unit

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
NEGATIVE = REPO_ROOT / "tests" / "typing_negative" / "scope_misuse.py"
POSITIVE = REPO_ROOT / "tests" / "typing" / "reveal_scopes.py"


def protocol_members(protocol: type) -> set[str]:
    """The attributes a ``Protocol`` declares (``typing`` keeps them in one place)."""
    members: set[str] = getattr(protocol, "__protocol_attrs__", set())
    if not members:  # 3.10 / 3.11 kept them under a private helper
        from typing import _get_protocol_attrs  # ty: ignore[missing-module-member]

        members = set(_get_protocol_attrs(protocol))
    return members


def test_t16_34_the_protocol_is_exactly_name_rank_carrier() -> None:
    """Growing ``ScopeLike`` is a MAJOR-version change (D-84): edit this test on purpose."""
    assert protocol_members(ScopeLike) == {"name", "rank", "carrier"}, (
        "ScopeLike's attribute set changed. It is a stable public contract of exactly "
        "three attributes (PRD 16 D-84); widening it breaks every downstream scope type "
        "and needs a major version, so update this assertion deliberately and not before."
    )


def test_t16_34_the_attributes_are_typed() -> None:
    hints = {
        name: get_type_hints(getattr(ScopeLike, name).fget)["return"]
        for name in ("name", "rank", "carrier")
    }
    assert hints == {"name": str, "rank": int, "carrier": Carrier}


def test_t16_34_the_protocol_is_runtime_checkable() -> None:
    assert isinstance(ScopeDef("a", 1, Carrier.NODE), ScopeLike)
    assert isinstance(Scope.REQUEST, ScopeLike)
    assert not isinstance(object(), ScopeLike)
    assert not isinstance("request", ScopeLike)

    class NoCarrier:
        name = "x"
        rank = 1

    assert not isinstance(NoCarrier(), ScopeLike)


def test_t16_34_carrier_is_closed_at_three() -> None:
    assert {c.name for c in Carrier} == {"CONTAINER", "NODE", "NONE"}


def run_mypy(target: pathlib.Path, tmp_path: pathlib.Path) -> subprocess.CompletedProcess[str]:
    """``mypy --strict`` over one file. The one place a checker is invoked.

    A port to ``ty`` or ``pyright`` changes this function and the expected
    marker below, nothing else.
    """
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "mypy",
            "--strict",
            "--cache-dir",
            str(tmp_path / ".mypy_cache"),
            str(target),
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )


def test_t16_33_a_scope_without_a_carrier_is_a_type_error(tmp_path: pathlib.Path) -> None:
    result = run_mypy(NEGATIVE, tmp_path)
    output = result.stdout + result.stderr
    assert result.returncode == 1, output
    assert "arg-type" in output, output
    assert 'missing following "ScopeLike" protocol member' in output, output
    assert "carrier" in output, output
    assert "Found 1 error" in output, output


def test_t16_33_a_scope_def_scope_and_a_user_dataclass_are_accepted(
    tmp_path: pathlib.Path,
) -> None:
    result = run_mypy(POSITIVE, tmp_path)
    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert "error:" not in output, output
    assert 'Revealed type is "lauren_di.types.ScopeLike"' in output, output
