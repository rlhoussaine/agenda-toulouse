"""Unit tests for the command-line interface."""

from datetime import date
from pathlib import Path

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
from agenda_toulouse.storage import open_database, read_events, read_reports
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


def test_update_stores_every_venue_even_when_one_is_down(
    runner: CliRunner, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def broken(_client: PoliteClient) -> list[Event]:
        raise httpx.ConnectError("site en panne")

    down = Collector(make_venue(slug="en-panne"), broken)
    working = Collector(make_venue(), lambda _client: [make_timed_event()])
    monkeypatch.setattr("agenda_toulouse.cli.COLLECTORS", {"a": down, "b": working})

    result = runner.invoke(main, ["update", "--database", str(tmp_path / "agenda.db")])

    assert result.exit_code == 0, result.output
    with open_database(tmp_path / "agenda.db") as connection:
        assert len(read_events(connection, date(2027, 1, 1))) == 1
        assert [report.succeeded for report in read_reports(connection)] == [False, True]


def test_build_writes_the_website_from_the_database(runner: CliRunner, tmp_path: Path) -> None:
    database, output = tmp_path / "agenda.db", tmp_path / "site"
    result = runner.invoke(main, ["build", "--database", str(database), "--output", str(output)])
    assert result.exit_code == 0, result.output
    assert {path.name for path in output.iterdir()} == {
        "index.html",
        "lieux.html",
        "etat.html",
        "mentions-legales.html",
        "fonts",
        "logos",
        "map",
        "pictures",
        "venues",
    }


def test_build_downloads_the_posters_with_a_key(
    runner: CliRunner, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    keys: list[str] = []

    def fake(_events: object, _output: Path, token: str, *_args: object) -> dict[str, str]:
        keys.append(token)
        return {}

    monkeypatch.setattr("agenda_toulouse.cli.download_posters", fake)
    options = ["--database", str(tmp_path / "agenda.db"), "--output", str(tmp_path / "site")]
    for key in ({"TMDB_TOKEN": ""}, {"TMDB_TOKEN": "key"}):
        result = runner.invoke(main, ["build", *options], env=key)
        assert result.exit_code == 0, result.output
    assert keys == ["key"]


@pytest.mark.parametrize("private", [True, False])
def test_build_shows_the_pictures_without_agreement_on_request_only(
    runner: CliRunner, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, *, private: bool
) -> None:
    asked: list[bool] = []

    def fake(_events: object, *, private: bool, posters: object) -> dict[object, object]:
        assert posters == {}
        asked.append(private)
        return {}

    monkeypatch.setattr("agenda_toulouse.cli.choose_events", fake)
    options = ["--database", str(tmp_path / "agenda.db"), "--output", str(tmp_path / "site")]
    result = runner.invoke(main, ["build", *options, *(["--private"] if private else [])])

    assert result.exit_code == 0, result.output
    assert asked == [private]
    assert ("noindex" in (tmp_path / "site" / "index.html").read_text("utf-8")) is private


def test_basemap_is_written(
    runner: CliRunner, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    output = tmp_path / "toulouse.pmtiles"
    monkeypatch.setattr("agenda_toulouse.cli.BASEMAP", output)
    monkeypatch.setattr("agenda_toulouse.cli.find_build", lambda _client, _today: "last build")
    monkeypatch.setattr(
        "agenda_toulouse.cli.download_basemap",
        lambda _client, url, path: path.write_text(url, encoding="utf-8"),
    )

    result = runner.invoke(main, ["basemap"])

    assert result.exit_code == 0, result.output
    assert output.read_text(encoding="utf-8") == "last build"
