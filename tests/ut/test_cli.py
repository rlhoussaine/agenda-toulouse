"""Unit tests for the command-line interface."""

from datetime import date

import httpx
import pytest
from click.testing import CliRunner
from tests.ut.factories import make_period_event, make_timed_event, make_venue

from agenda_toulouse import __version__
from agenda_toulouse.__main__ import main as module_entry_point
from agenda_toulouse.cli import main
from agenda_toulouse.collectors import COLLECTORS
from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import Event
from agenda_toulouse.web import PoliteClient

pytestmark = pytest.mark.unit


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


def test_python_m_uses_the_cli() -> None:
    assert module_entry_point is main


def test_version(runner: CliRunner) -> None:
    result = runner.invoke(main, ["--version"])
    assert result.exit_code == 0
    assert __version__ in result.output


def test_collect_displays_the_events(runner: CliRunner, monkeypatch: pytest.MonkeyPatch) -> None:
    events = [make_timed_event(), make_period_event(date(2027, 3, 1), date(2027, 3, 9))]
    fake = Collector(venue=make_venue(), collect=lambda _client: events)
    monkeypatch.setitem(COLLECTORS, "theatre-sorano", fake)

    result = runner.invoke(main, ["collect", "theatre-sorano"])

    assert result.exit_code == 0, result.output
    assert "2027-01-15 20:30  Le Cid" in result.output
    assert "2027-03-01 > 2027-03-09  Une exposition" in result.output


def test_collect_fails_when_the_website_is_down(
    runner: CliRunner, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(_client: PoliteClient) -> list[Event]:
        raise httpx.ConnectError("site en panne")

    monkeypatch.setitem(COLLECTORS, "theatre-sorano", Collector(make_venue(), broken))

    result = runner.invoke(main, ["collect", "theatre-sorano"])

    assert result.exit_code == 1
    assert "site en panne" in result.output


def test_unknown_venue_is_rejected(runner: CliRunner) -> None:
    assert runner.invoke(main, ["collect", "inconnu"]).exit_code == 2


def test_invalid_log_level_is_rejected(runner: CliRunner) -> None:
    result = runner.invoke(main, ["--log-level", "verbose", "collect", "theatre-sorano"])
    assert result.exit_code == 2
