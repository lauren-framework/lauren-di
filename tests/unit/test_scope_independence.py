"""T16-27: the independence gate (PRD 16 §5.11, D-79).

"No downstream is constrained by ``Scope``" is a property of the code, so it is
checked as one. An AST walk of ``lauren_di/`` finds every reference to ``Scope``
and every ``isinstance`` on a scope; outside ``types.py`` there must be none. The
PRD allows one more site, the expression that builds the default ladder when
``scopes=None``; this implementation reads ``DEFAULT_LADDER`` from ``types.py``
instead, so the allowance is unused and the gate is stricter than the text. The
one exemption is the package's own re-export (``from .types import Scope`` in
``__init__.py``), which is the public spelling and not a use.

The walker is exercised against snippets first, so the gate cannot go green by
silently matching nothing.
"""

from __future__ import annotations

import ast
import pathlib

import pytest

pytestmark = pytest.mark.unit

TESTS = pathlib.Path(__file__).resolve().parents[1]
PACKAGE = TESTS.parent / "src" / "lauren_di"

#: Names that are the built-in scope type or the shipped value object.
FORBIDDEN_OPERANDS = {"Scope", "ScopeDef"}


def scope_references(source: str) -> list[tuple[int, str]]:
    """Every ``Scope`` reference and scope ``isinstance`` in ``source``."""
    found: list[tuple[int, str]] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Name) and node.id == "Scope":
            found.append((node.lineno, "name Scope"))
        elif isinstance(node, ast.Attribute) and node.attr == "Scope":
            found.append((node.lineno, "attribute .Scope"))
        elif isinstance(node, ast.alias) and node.name == "Scope":
            found.append((getattr(node, "lineno", 0), "import Scope"))
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in {"isinstance", "issubclass"}
            and len(node.args) == 2
        ):
            operands = {n.id for n in ast.walk(node.args[1]) if isinstance(n, ast.Name)} | {
                n.attr for n in ast.walk(node.args[1]) if isinstance(n, ast.Attribute)
            }
            if operands & FORBIDDEN_OPERANDS:
                found.append((node.lineno, "isinstance on a scope"))
    return found


def test_the_walker_catches_every_form_it_claims_to() -> None:
    assert scope_references("x = Scope.REQUEST") == [(1, "name Scope")]
    assert scope_references("import lauren_di\nx = lauren_di.Scope") == [(2, "attribute .Scope")]
    assert scope_references("from lauren_di.types import Scope") != []
    assert scope_references("isinstance(s, ScopeDef)") == [(1, "isinstance on a scope")]
    assert scope_references("isinstance(s, (int, ScopeDef))") == [(1, "isinstance on a scope")]
    assert scope_references("issubclass(s, types.Scope)") != []
    assert scope_references("isinstance(s, ScopeSet)") == []  # a ladder is not a scope
    assert scope_references("x = scope.carrier is Carrier.NODE") == []


def test_the_package_has_files_to_check() -> None:
    assert (PACKAGE / "types.py").is_file()
    assert len(sorted(PACKAGE.glob("*.py"))) >= 8


def test_t16_27_only_types_py_names_scope_and_nothing_tests_isinstance_on_one() -> None:
    offences: list[str] = []
    for path in sorted(PACKAGE.rglob("*.py")):
        if path.name == "types.py" and path.parent == PACKAGE:
            continue
        for line, what in scope_references(path.read_text(encoding="utf-8")):
            if path.name == "__init__.py" and path.parent == PACKAGE and what == "import Scope":
                continue  # the public re-export: ``from .types import Scope``, nothing else
            offences.append(f"{path.relative_to(PACKAGE.parent)}:{line}: {what}")
    assert offences == [], "outside types.py a scope is read only through ScopeLike:\n" + "\n".join(
        offences
    )


def test_t16_27_types_py_never_tests_isinstance_on_a_scope_either() -> None:
    """Inside ``types.py`` ``Scope`` may be *defined*, but never tested for."""
    source = (PACKAGE / "types.py").read_text(encoding="utf-8")
    tested = [what for _, what in scope_references(source) if what == "isinstance on a scope"]
    assert tested == []


def test_t16_25_the_foreign_kits_never_import_scope() -> None:
    """Two of the three conformance ladders are built without the built-in type."""
    source = (TESTS / "scope_kits_foreign.py").read_text(encoding="utf-8")
    assert scope_references(source) == []
