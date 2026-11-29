"""The rule that makes these tests *downstream*: they use only the public API (T16-43).

A consumer cannot reach into ``lauren_di._container`` or read ``scope._cache``; if one of
these tests did, it would pass for a maintainer and prove nothing about a user. So the
rule is checked, not trusted: an AST walk over every program and test in this directory.
"""

from __future__ import annotations

import ast
import pathlib

import pytest

pytestmark = pytest.mark.downstream

HERE = pathlib.Path(__file__).parent
FILES = sorted([*HERE.glob("*.py"), *(HERE / "programs").glob("*.py")])
#: Typing fixtures are consumer code too.
FILES += [
    HERE.parent / "typing" / "consumer_scopes.py",
    HERE.parent / "typing_negative" / "consumer_scope_misuse.py",
]
#: This file names the forbidden spellings in strings only; the harness files below use
#: the repository's own test helpers, not lauren_di internals.
SELF = pathlib.Path(__file__)


def violations(source: str) -> list[str]:
    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom) and node.module:
            parts = node.module.split(".")
            if parts[0] == "lauren_di" and any(p.startswith("_") for p in parts[1:]):
                found.append(f"{node.lineno}: imports private module {node.module}")
            if parts[0] == "lauren_di" and any(a.name.startswith("_") for a in node.names):
                found.append(f"{node.lineno}: imports a private name from {node.module}")
        elif isinstance(node, ast.Import):
            for alias in node.names:
                parts = alias.name.split(".")
                if parts[0] == "lauren_di" and any(p.startswith("_") for p in parts[1:]):
                    found.append(f"{node.lineno}: imports private module {alias.name}")
        elif isinstance(node, ast.Attribute):
            attr = node.attr
            private = attr.startswith("_") and not (attr.startswith("__") and attr.endswith("__"))
            if private and not (
                isinstance(node.value, ast.Name) and node.value.id in {"self", "cls"}
            ):
                found.append(f"{node.lineno}: reads private attribute .{attr}")
    return found


def test_the_walker_catches_what_it_claims_to() -> None:
    assert violations("from lauren_di._container import X") != []
    assert violations("from lauren_di import _describe") != []
    assert violations("import lauren_di._scope") != []
    assert violations("scope._cache") != []
    assert violations("from lauren_di.types import DEFAULT_LADDER") == []
    assert violations("x = lauren_di.__all__; y = self._own") == []


def test_there_are_downstream_files_to_check() -> None:
    assert len([f for f in FILES if f.parent.name == "programs"]) >= 5
    assert all(f.is_file() for f in FILES)


@pytest.mark.parametrize("path", [f for f in FILES if f != SELF], ids=lambda p: p.name)
def test_t16_43_a_downstream_file_uses_only_the_public_api(path: pathlib.Path) -> None:
    assert violations(path.read_text(encoding="utf-8")) == [], path
