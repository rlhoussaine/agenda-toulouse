"""Integration tests: run the installed package as a real process."""

import subprocess
import sys

import pytest

pytestmark = pytest.mark.integration


def test_python_m_runs() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "agenda_toulouse", "hello"],
        capture_output=True,
        check=True,
        text=True,
        timeout=60,
    )
    assert "Hello World, from Agenda Toulouse!" in result.stdout
