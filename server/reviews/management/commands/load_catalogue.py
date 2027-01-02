"""Add the venues and the shows of the agenda, after each collection."""

import json
from argparse import ArgumentParser
from datetime import date
from pathlib import Path

from django.core.management.base import BaseCommand

from reviews.models import Show, Venue


class Command(BaseCommand):
    """Add the venues and the shows of the agenda, from the file written with the pages."""

    help = "Add the venues and the shows of the agenda, from the file catalogue.json."

    def add_arguments(self, parser: ArgumentParser) -> None:
        """Read the path of the file."""
        parser.add_argument("path", type=Path)

    def handle(self, *args: object, **options: Path) -> None:
        """Add or update each one. None is removed: people may have seen it."""
        del args
        catalogue = json.loads(options["path"].read_text(encoding="utf-8"))
        Venue.objects.bulk_create(
            [Venue(id=slug, name=name) for slug, name in catalogue["venues"].items()],
            update_conflicts=True,
            unique_fields=["id"],
            update_fields=["name"],
        )
        shows = [
            Show(
                id=identifier,
                title=show["title"],
                venue=show["venue"],
                first_day=date.fromisoformat(show["first_day"]),
                last_day=date.fromisoformat(show["last_day"]),
            )
            for identifier, show in catalogue["shows"].items()
        ]
        # The past performances are no longer in the file: keep the first day already known.
        known = dict(Show.objects.values_list("id", "first_day"))
        for show in shows:
            show.first_day = min(show.first_day, known.get(show.id, show.first_day))
        Show.objects.bulk_create(
            shows,
            update_conflicts=True,
            unique_fields=["id"],
            update_fields=["title", "venue", "first_day", "last_day"],
        )
        self.stdout.write(f"{len(shows)} shows")
