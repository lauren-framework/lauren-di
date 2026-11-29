"""Helpers for the downstream suite (imported by name; ``conftest.py`` puts this directory on the path): run a consumer program in-process or in the wheel.

A *downstream program* is a standalone file under ``programs/`` with a ``run()`` that
returns a JSON-able report and a ``__main__`` that prints it. The same file is executed
two ways: in this interpreter (cheap, many assertions) and as a real separate process
in a fresh venv holding only the built wheel (the consumer's actual situation). Equal
reports from both prove the checkout and the artefact behave identically.
"""

from __future__ import annotations

import json
import pathlib
import runpy
import subprocess
from typing import Any

import wheel_venv

HERE = pathlib.Path(__file__).parent
PROGRAMS = HERE / "programs"


def run_in_process(name: str) -> dict[str, Any]:
    """Run ``programs/<name>.py``'s ``run()`` in this interpreter."""
    namespace = runpy.run_path(str(PROGRAMS / f"{name}.py"), run_name=f"downstream_{name}")
    # Round-trip through JSON so both execution modes compare like for like.
    report: dict[str, Any] = json.loads(json.dumps(namespace["run"]()))
    return report


def run_in_wheel(install: wheel_venv.FreshInstall, name: str) -> dict[str, Any]:
    """Run ``programs/<name>.py`` as a script in the fresh venv, warnings as errors."""
    result = subprocess.run(
        [str(install.python), "-W", "error", str(PROGRAMS / f"{name}.py")],
        cwd=str(install.venv.parent),
        capture_output=True,
        text=True,
        timeout=120,
        env=wheel_venv.clean_environment(),
        check=False,
    )
    assert result.returncode == 0, (
        f"{name} failed in the fresh venv:\n{result.stdout}\n{result.stderr}"
    )
    report: dict[str, Any] = json.loads(result.stdout)
    return report
