"""Théâtre Sorano: https://www.theatre-sorano.fr."""

from collections.abc import Sequence

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import Category, Event, Venue
from agenda_toulouse.readers.the_events_calendar import read_events
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "theatre-sorano",
        "name": "Théâtre Sorano",
        "address": "35 allées Jules-Guesde, 31000 Toulouse",
        "latitude": 43.5941,
        "longitude": 1.4490,
        "website": "https://www.theatre-sorano.fr",
    }
)


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the agenda. The website gives no category: everything is theatre."""
    return read_events(client, str(VENUE.website), venue=VENUE.slug, category=Category.THEATRE)


COLLECTOR = Collector(venue=VENUE, collect=collect)
