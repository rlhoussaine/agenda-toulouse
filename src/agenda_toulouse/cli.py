"""Command-line interface for Agenda Toulouse."""

import logging
from datetime import datetime
from pathlib import Path

import click
import httpx

from agenda_toulouse.basemap import download_basemap, find_build
from agenda_toulouse.collectors import COLLECTORS
from agenda_toulouse.collectors.base import run
from agenda_toulouse.icons import choose_venues, download_icons
from agenda_toulouse.logging_config import configure_logging
from agenda_toulouse.models import PARIS, Event, PeriodEvent, TimedEvent
from agenda_toulouse.pictures import choose_events, download_pictures
from agenda_toulouse.posters import download_posters
from agenda_toulouse.site import HOSTS, build_site
from agenda_toulouse.storage import (
    open_database,
    read_events,
    read_reports,
    read_venues,
    save_collection,
)
from agenda_toulouse.web import PoliteClient

logger = logging.getLogger(__name__)

BASEMAP = Path(__file__).parent / "map" / "toulouse.pmtiles"
LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")


database_option = click.option(
    "--database",
    type=click.Path(dir_okay=False, path_type=Path),
    default="agenda.db",
    show_default=True,
    help="SQLite file, created if needed.",
)


@click.group()
@click.version_option(package_name="agenda_toulouse")
@click.option(
    "--log-level",
    type=click.Choice(LOG_LEVELS, case_sensitive=False),
    default="INFO",
    show_default=True,
    help="Logging verbosity.",
)
def main(log_level: str) -> None:
    """Agenda des événements culturels de Toulouse."""
    configure_logging(log_level.upper())


@main.command()
@click.argument("venue", type=click.Choice(sorted(COLLECTORS)))
def collect(venue: str) -> None:
    """Collect the agenda of VENUE and display it, without storing anything."""
    with PoliteClient() as client:
        events, report = run(COLLECTORS[venue], client)
    for event in events:
        click.echo(f"{_when(event)}  {event.title}")
    if report.error is not None:
        raise click.ClickException(report.error)
    logger.info("%d events collected for %s", report.event_count, venue)


@main.command()
@database_option
def update(database: Path) -> None:
    """Collect the agenda of all venues and store it.

    A venue in error does not stop the other ones, and does not make the command
    fail: the error is stored, for the status page.
    """
    today = datetime.now(PARIS).date()
    with PoliteClient() as client, open_database(database) as connection:
        for collector in COLLECTORS.values():
            events, report = run(collector, client)
            save_collection(connection, collector.venue, events, report, today)
            logger.info("%s: %d events", collector.venue.slug, report.event_count)


@main.command()
@database_option
@click.option(
    "--output",
    type=click.Path(file_okay=False, path_type=Path),
    default="site",
    show_default=True,
    help="Directory of the website, created if needed.",
)
@click.option(
    "--tmdb-token",
    envvar="TMDB_TOKEN",
    help="Key of TMDB, for the posters of the films. Without it, they have a drawing.",
)
@click.option(
    "--private",
    is_flag=True,
    help="Private preview: show the pictures and logos of all venues, even without their "
    "agreement. Never put it online.",
)
@click.option(
    "--host",
    type=click.Choice(list(HOSTS)),
    default="github",
    show_default=True,
    help="Who serves the website: the legal notice must name it.",
)
@click.option(
    "--accounts",
    is_flag=True,
    help="Link to the accounts: their server (see server/) must be on the same address.",
)
def build(
    database: Path,
    output: Path,
    tmdb_token: str | None,
    *,
    private: bool,
    host: str,
    accounts: bool,
) -> None:
    """Generate the website from the stored agenda."""
    now = datetime.now(PARIS)
    with open_database(database) as connection:
        events = read_events(connection, now.date())
        posters = {}
        if tmdb_token:
            with httpx.Client(timeout=30) as client:
                posters = download_posters(events, output, tmdb_token, now.date(), client)
        with_picture = choose_events(events, private=private, posters=posters)
        venues = read_venues(connection)
        build_site(
            output,
            venues=venues,
            events=events,
            reports=read_reports(connection),
            now=now,
            posters=posters,
            pictures=download_pictures(with_picture, output),
            icons=download_icons(choose_venues(venues, private=private), output),
            private=private,
            host=host,
            accounts=accounts,
        )
    logger.info("Website written in %s", output)


@main.command()
def basemap() -> None:
    """Download again the background of the map, from the data of OpenStreetMap.

    Only useful if the streets change or if the map must show a larger area.
    """
    today = datetime.now(PARIS).date()
    with httpx.Client(timeout=60) as client:
        download_basemap(client, find_build(client, today), BASEMAP)
    logger.info("Background of the map written in %s", BASEMAP)


def _when(event: Event) -> str:
    if isinstance(event, TimedEvent):
        return f"{event.starts_at:%Y-%m-%d %H:%M}"
    if isinstance(event, PeriodEvent):
        if event.first_day == event.last_day:
            return f"{event.first_day}      "
        return f"{event.first_day} > {event.last_day}"
    msg = f"Unknown kind of event: {type(event).__name__}"
    raise TypeError(msg)
