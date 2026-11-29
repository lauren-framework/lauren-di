"""What a consumer who ``pip install``s the wheel gets (T16-45 … T16-47).

Everything here runs as a real separate process in a fresh virtual environment that
holds the built wheel and nothing else, with ``PYTHONPATH`` stripped and the working
directory outside the checkout, so import-time coupling, packaging and ``__all__`` are
exercised the way a downstream project meets them. The wheel is built once per session
(``tests/wheel_fixtures.py``); each probe after that costs about a second.
"""

from __future__ import annotations

import pathlib
import re
import subprocess
from typing import Any

import pytest
from downstream import PROGRAMS, run_in_process, run_in_wheel

import lauren_di
from wheel_venv import FreshInstall, clean_environment

pytestmark = pytest.mark.downstream

ROOT = pathlib.Path(__file__).resolve().parents[2]

#: The personas whose programs are also run in the wheel. Their reports must equal the
#: in-process ones: same behaviour from the checkout and from the artefact.
PERSONAS = (
    "p1_lifetimes_app",
    "p2_library_aliases",
    "p3_duck_typed_scopes",
    "p4_v0_program",
    "p7_hosts",
)


@pytest.mark.parametrize("name", PERSONAS)
def test_t16_45_a_persona_program_behaves_identically_in_the_installed_wheel(
    installed_wheel: FreshInstall, name: str
) -> None:
    assert run_in_wheel(installed_wheel, name) == run_in_process(name)


_SURFACE_PROBE = """
import json, sys
before = set(sys.modules)  # the interpreter's own start-up (a sitecustomize, say)
import lauren_di
import lauren_di.types
stdlib = set(sys.stdlib_module_names)
third_party = sorted(
    m for m in set(sys.modules) - before
    if "." not in m and m not in stdlib and m != "lauren_di" and not m.startswith("_")
)
ladder = lauren_di.types.DEFAULT_LADDER
print(json.dumps({
    "all": sorted(lauren_di.__all__),
    "file": lauren_di.__file__,
    "third_party": third_party,
    "default_levels": [(lv.name, lv.rank, lv.carrier.value) for lv in ladder],
    "default": ladder.default.name,
    "default_node": ladder.default_node.name,
    "default_ladder_exported": hasattr(lauren_di, "DEFAULT_LADDER") and "DEFAULT_LADDER" in lauren_di.__all__,
    "same_container": lauren_di.DIContainer().scopes is ladder,
    "unresolved": [n for n in lauren_di.__all__ if not hasattr(lauren_di, n)],
}))
"""


def test_t16_46_the_installed_public_surface_has_the_four_new_names_and_nothing_private(
    installed_wheel: FreshInstall,
) -> None:
    report: dict[str, Any] = installed_wheel.probe(_SURFACE_PROBE)
    exported = report["all"]
    assert {"Carrier", "ScopeLike", "ScopeDef", "ScopeSet"} <= set(exported)
    assert not [name for name in exported if name.startswith("_")]
    assert report["unresolved"] == []
    assert exported == sorted(lauren_di.__all__)  # the wheel and the checkout agree
    assert len(exported) == 42
    assert pathlib.Path(report["file"]).is_relative_to(installed_wheel.venv)


def test_t16_46_default_ladder_is_the_one_a_bare_container_uses_and_is_not_public(
    installed_wheel: FreshInstall,
) -> None:
    report: dict[str, Any] = installed_wheel.probe(_SURFACE_PROBE)
    assert report["default_levels"] == [
        ["transient", 0, "none"],
        ["request", 1, "node"],
        ["singleton", 2, "container"],
    ]
    assert report["default"] == "singleton" and report["default_node"] == "request"
    assert report["same_container"] is True
    assert report["default_ladder_exported"] is False


def test_t16_46_importing_with_warnings_as_errors_loads_no_third_party_module(
    installed_wheel: FreshInstall,
) -> None:
    result = installed_wheel.run(
        "import warnings; warnings.simplefilter('error'); import lauren_di"
    )
    assert result.returncode == 0, result.stderr
    strict = subprocess.run(
        [str(installed_wheel.python), "-W", "error", "-c", "import lauren_di, lauren_di.types"],
        cwd=str(installed_wheel.venv.parent),
        capture_output=True,
        text=True,
        env=clean_environment(),
        timeout=120,
        check=False,
    )
    assert strict.returncode == 0, strict.stderr
    report: dict[str, Any] = installed_wheel.probe(_SURFACE_PROBE)
    assert report["third_party"] == []


def test_t16_46_the_wheel_ships_the_typing_marker_consumers_rely_on(
    installed_wheel: FreshInstall,
) -> None:
    assert (installed_wheel.package / "py.typed").is_file()


# -- T16-47: the documented examples, verbatim, as downstream programs ---------------------

_FENCE = re.compile(r"```python( fragment| run| skip)?\n(.*?)```", re.S)


def _run_source(install: FreshInstall, source: str) -> None:
    result = subprocess.run(
        [str(install.python), "-W", "error", "-c", source],
        cwd=str(install.venv.parent),
        capture_output=True,
        text=True,
        env=clean_environment(),
        timeout=120,
        check=False,
    )
    assert result.returncode == 0, f"{source[:200]}\n--\n{result.stdout}\n{result.stderr}"


def _prd_16_programs() -> list[str]:
    text = next((ROOT / "prds").glob("16-*.md")).read_text(encoding="utf-8")
    return [code for _, code in _FENCE.findall(text) if "from lauren_di import" in code]


def test_t16_47_prd_16_has_the_five_runnable_examples_this_suite_executes() -> None:
    """Pinned: a PRD example added or removed is a deliberate edit of this test."""
    assert len(_prd_16_programs()) == 5


@pytest.mark.parametrize("source", _prd_16_programs(), ids=lambda s: s.strip().splitlines()[0])
def test_t16_47_the_prd_16_examples_run_verbatim_in_the_wheel(
    installed_wheel: FreshInstall, source: str
) -> None:
    """§5.2, §5.3 (twice), §5.10 and §5.12, exactly as the PRD prints them."""
    _run_source(installed_wheel, source)


def _guide_programs() -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    for page in ("bring-your-own-scope.md", "scopes.md"):
        text = (ROOT / "docs" / "guides" / page).read_text(encoding="utf-8")
        for match in re.finditer(r"<!-- docs-contract: run -->\n```python\n(.*?)```", text, re.S):
            code = match.group(1)
            if "ScopeSet" in code or "ScopeDef" in code:
                found.append((page, code))
    return found


def test_t16_47_the_guides_have_the_scope_examples_this_suite_executes() -> None:
    pages = [page for page, _ in _guide_programs()]
    assert pages.count("bring-your-own-scope.md") == 4
    assert pages.count("scopes.md") >= 1


@pytest.mark.parametrize(
    "source", [code for _, code in _guide_programs()], ids=lambda s: s.strip().splitlines()[0][:40]
)
def test_t16_47_the_guides_scope_examples_run_verbatim_in_the_wheel(
    installed_wheel: FreshInstall, source: str
) -> None:
    _run_source(installed_wheel, source)


def test_the_programs_directory_is_what_this_module_runs() -> None:
    assert sorted(path.stem for path in PROGRAMS.glob("p*.py")) == sorted(PERSONAS)
