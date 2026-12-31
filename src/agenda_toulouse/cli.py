"""Command-line interface for Agenda Toulouse."""

import logging

import click

from agenda_toulouse.collectors import COLLECTORS
from agenda_toulouse.collectors.base import run
from agenda_toulouse.logging_config import configure_logging
from agenda_toulouse.models import Event, PeriodEvent, TimedEvent
from agenda_toulouse.web import PoliteClient

logger = logging.getLogger(__name__)

LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")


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


def _when(event: Event) -> str:
    if isinstance(event, TimedEvent):
        return f"{event.starts_at:%Y-%m-%d %H:%M}"
    if isinstance(event, PeriodEvent):
        if event.first_day == event.last_day:
            return f"{event.first_day}      "
        return f"{event.first_day} > {event.last_day}"
    msg = f"Unknown kind of event: {type(event).__name__}"
    raise TypeError(msg)
