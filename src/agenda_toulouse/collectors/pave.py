"""Théâtre du Pavé: https://theatredupave.org."""

from collections.abc import Sequence

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import Category, Event, Venue
from agenda_toulouse.readers.the_events_calendar import read_events
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "theatre-du-pave",
        "name": "Théâtre du Pavé",
        "address": "34 rue Maran, 31400 Toulouse",
        "latitude": 43.5809,
        "longitude": 1.4475,
        "website": "https://theatredupave.org",
    }
)

# The website fills in a "Genre" field. These ones are not theatre.
CATEGORY_BY_GENRE = {
    "Détours de chant": Category.CONCERT,
    "Table ronde": Category.OTHER,
}


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the agenda. Everything is theatre, except the genres above."""
    return read_events(
        client,
        str(VENUE.website),
        venue=VENUE.slug,
        category=Category.THEATRE,
        category_by_genre=CATEGORY_BY_GENRE,
    )


COLLECTOR = Collector(venue=VENUE, collect=collect)
