"""Typing from the consumer's side (T16-42).

A downstream project type-checks its own code against ``lauren_di`` *as installed*: the
checker is pointed at the fresh venv that holds only the wheel (so ``py.typed`` and the
shipped annotations are what it reads, not ``src/``), and the project file is copied to
an empty directory so none of this repository's configuration applies. mypy runs in
``--strict``; ty runs with its defaults. Both must accept the good file and reject
exactly the four marked lines of the bad one.
"""

from __future__ import annotations

import pathlib
import re
import shutil
import subprocess
import sys

import pytest

from wheel_venv import FreshInstall, clean_environment

pytestmark = pytest.mark.downstream

ROOT = pathlib.Path(__file__).resolve().parents[2]
GOOD = ROOT / "tests" / "typing" / "consumer_scopes.py"
BAD = ROOT / "tests" / "typing_negative" / "consumer_scope_misuse.py"


def _copy(tmp_path: pathlib.Path, source: pathlib.Path) -> pathlib.Path:
    project = tmp_path / "project"
    project.mkdir(exist_ok=True)
    target = project / source.name
    shutil.copy(source, target)
    return target


def _mypy(install: FreshInstall, file: pathlib.Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "mypy",
            "--strict",
            "--python-executable",
            str(install.python),
            "--cache-dir",
            str(file.parent / ".mypy_cache"),
            "--config-file",
            "",
            "--show-error-codes",
            "--no-pretty",
            file.name,
        ],
        cwd=file.parent,
        capture_output=True,
        text=True,
        timeout=300,
        env=clean_environment(),
        check=False,
    )


def _ty(install: FreshInstall, file: pathlib.Path) -> subprocess.CompletedProcess[str]:
    ty = pathlib.Path(sys.executable).parent / "ty"
    return subprocess.run(
        [
            str(ty),
            "check",
            "--python",
            str(install.venv),
            "--output-format",
            "concise",
            "--color",
            "never",
            file.name,
        ],
        cwd=file.parent,
        capture_output=True,
        text=True,
        timeout=300,
        env=clean_environment(),
        check=False,
    )


def _marked_lines(source: pathlib.Path) -> list[int]:
    return [
        number
        for number, line in enumerate(source.read_text(encoding="utf-8").splitlines(), start=1)
        if re.search(r"# ERROR \d", line)
    ]


def test_t16_42_mypy_strict_accepts_a_consumer_project_using_the_installed_wheel(
    installed_wheel: FreshInstall, tmp_path: pathlib.Path
) -> None:
    result = _mypy(installed_wheel, _copy(tmp_path, GOOD))
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Success: no issues found" in result.stdout


def test_t16_42_mypy_strict_rejects_exactly_the_four_marked_misuses(
    installed_wheel: FreshInstall, tmp_path: pathlib.Path
) -> None:
    result = _mypy(installed_wheel, _copy(tmp_path, BAD))
    assert result.returncode == 1, result.stdout + result.stderr
    reported = sorted({int(m.group(1)) for m in re.finditer(r"\.py:(\d+): error", result.stdout)})
    assert reported == _marked_lines(BAD), result.stdout
    assert "Found 4 errors" in result.stdout
    assert "arg-type" in result.stdout


def test_t16_42_ty_accepts_a_consumer_project_using_the_installed_wheel(
    installed_wheel: FreshInstall, tmp_path: pathlib.Path
) -> None:
    result = _ty(installed_wheel, _copy(tmp_path, GOOD))
    assert result.returncode == 0, result.stdout + result.stderr


def test_t16_42_ty_rejects_exactly_the_four_marked_misuses(
    installed_wheel: FreshInstall, tmp_path: pathlib.Path
) -> None:
    result = _ty(installed_wheel, _copy(tmp_path, BAD))
    assert result.returncode == 1, result.stdout + result.stderr
    reported = sorted(
        {int(m.group(1)) for m in re.finditer(r"\.py:(\d+):\d+: error", result.stdout)}
    )
    assert reported == _marked_lines(BAD), result.stdout
