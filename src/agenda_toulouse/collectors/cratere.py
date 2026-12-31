"""Cinéma Le Cratère: https://www.cinemalecratere.fr."""

from collections.abc import Sequence

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import Category, Event, Venue
from agenda_toulouse.readers.schema_org import read_events
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "cinema-le-cratere",
        "name": "Cinéma Le Cratère",
        "address": "95 Grande-Rue Saint-Michel, 31400 Toulouse",
        "latitude": 43.5889,
        "longitude": 1.4460,
        "website": "https://www.cinemalecratere.fr",
    }
)
SCREENINGS = "https://www.cinemalecratere.fr/films"


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read all the screenings, listed on a single page."""
    return read_events(
        client.get(SCREENINGS).text,
        event_type="ScreeningEvent",
        venue=VENUE.slug,
        category=Category.CINEMA,
    )


COLLECTOR = Collector(venue=VENUE, collect=collect)
