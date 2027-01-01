"""Muséum de Toulouse, natural history museum: https://museum.toulouse-metropole.fr."""

from collections.abc import Sequence

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import Category, Event, Venue
from agenda_toulouse.readers.toulouse_city import read_events
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "museum-de-toulouse",
        "name": "Muséum de Toulouse",
        "address": "35 allées Jules-Guesde, 31000 Toulouse",
        "latitude": 43.5942,
        "longitude": 1.4490,
        "website": "https://museum.toulouse-metropole.fr",
    }
)

# Identifiers used by the website.
PLACE = 136
CATEGORY_BY_TYPE = {
    15: Category.WORKSHOP,  # Ateliers - Animations - Stages
    178239: Category.CINEMA,  # Projections
    163580: Category.TALK,  # Rencontres - Conférences
    12: Category.VISIT,  # Visites
    13: Category.EXHIBITION,  # Expositions
}


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the events given on site, not those in other places."""
    return read_events(
        client,
        str(VENUE.website),
        venue=VENUE.slug,
        place=PLACE,
        category_by_type=CATEGORY_BY_TYPE,
    )


COLLECTOR = Collector(venue=VENUE, collect=collect)
