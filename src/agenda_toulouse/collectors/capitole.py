"""Théâtre du Capitole, home of the national opera: https://opera.toulouse.fr."""

from collections.abc import Sequence

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import Category, Event, Venue
from agenda_toulouse.readers.capitole_tickets import TicketOffice
from agenda_toulouse.readers.toulouse_city import read_events
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "theatre-du-capitole",
        "name": "Théâtre du Capitole",
        "address": "Place du Capitole, 31000 Toulouse",
        "latitude": 43.6042,
        "longitude": 1.4444,
        "website": "https://opera.toulouse.fr",
    }
)

# Identifiers used by the website.
CAPITOLE_PLACE = 24
CATEGORY_BY_TYPE = {
    5: Category.OPERA,
    6: Category.CONCERT,
    7: Category.CONCERT,  # Récital
    23: Category.DANCE,  # Ballet
}


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the performances given at the theatre, not those on tour."""
    return read_events(
        client,
        str(VENUE.website),
        venue=VENUE.slug,
        place=CAPITOLE_PLACE,
        category_by_type=CATEGORY_BY_TYPE,
        ticket_office=TicketOffice(client),
    )


COLLECTOR = Collector(venue=VENUE, collect=collect)
