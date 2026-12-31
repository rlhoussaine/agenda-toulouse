"""Unit tests for the package skeleton."""

import logging
import re
from importlib.metadata import version

import pytest
from hypothesis import given
from hypothesis import strategies as st

import agenda_toulouse
from agenda_toulouse.logging_config import configure_logging

pytestmark = pytest.mark.unit


def test_version_matches_distribution_metadata() -> None:
    assert agenda_toulouse.__version__ == version("agenda_toulouse")


def test_configure_logging_emits_utc_iso8601(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("DEBUG")
    logging.getLogger("agenda_toulouse.test").debug("probe %d", 42)

    err = capsys.readouterr().err
    assert re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z \| DEBUG ", err)
    assert err.rstrip().endswith("agenda_toulouse.test | probe 42")


def test_configure_logging_is_idempotent() -> None:
    configure_logging()
    configure_logging(logging.WARNING)

    root = logging.getLogger()
    assert [h.get_name() for h in root.handlers].count("agenda_toulouse") == 1
    assert root.level == logging.WARNING


@given(level=st.sampled_from(["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]))
def test_configure_logging_accepts_level_names(level: str) -> None:
    configure_logging(level)
    assert logging.getLogger().level == logging.getLevelNamesMapping()[level]
