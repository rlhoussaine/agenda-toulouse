"""Musée des Augustins, fine arts museum: https://augustins.toulouse.fr."""

from collections.abc import Sequence

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import Category, Event, Venue
from agenda_toulouse.readers.toulouse_city import read_events
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "musee-des-augustins",
        "name": "Musée des Augustins",
        "address": "21 rue de Metz, 31000 Toulouse",
        "latitude": 43.6006,
        "longitude": 1.4459,
        "website": "https://augustins.toulouse.fr",
    }
)

# Identifiers used by the website.
PLACE = 954
CATEGORY_BY_TYPE = {
    98: Category.WORKSHOP,  # Atelier - Animation
    1099: Category.CONCERT,  # Concert
    980: Category.TALK,  # Conférence
    1195: Category.EXHIBITION,  # Exposition
    1182: Category.TALK,  # Rencontre
    22: Category.WORKSHOP,  # Stage
    26: Category.VISIT,  # Visite guidée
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
