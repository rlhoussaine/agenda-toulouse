"""Command-line interface for Agenda Toulouse."""

import logging

import click

from agenda_toulouse.logging_config import configure_logging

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
@click.argument("name", default="World")
def hello(name: str) -> None:
    """Say hello to NAME."""
    logger.debug("Greeting %s", name)
    click.echo(f"Hello {name}, from Agenda Toulouse!")
