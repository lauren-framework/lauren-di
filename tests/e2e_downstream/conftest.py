"""Fixtures for the downstream suite; the helpers live in :mod:`downstream`."""

from __future__ import annotations

import pathlib
import sys
from typing import Any

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).parent))

from downstream import run_in_process


@pytest.fixture(scope="session")
def in_process() -> Any:
    """``in_process(name)``: a program's report from this interpreter."""
    return run_in_process
