"""Musée Saint-Raymond, archaeology museum: https://saintraymond.toulouse.fr."""

from collections.abc import Sequence

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import Category, Event, Venue
from agenda_toulouse.readers.toulouse_city import read_events
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "musee-saint-raymond",
        "name": "Musée Saint-Raymond",
        "address": "1 ter place Saint-Sernin, 31000 Toulouse",
        "latitude": 43.6078,
        "longitude": 1.4414,
        "website": "https://saintraymond.toulouse.fr",
    }
)

# Identifiers used by the website.
PLACE = 37
CATEGORY_BY_TYPE = {
    29: Category.WORKSHOP,  # Atelier - Animation
    32: Category.TALK,  # Conférence
    30: Category.VISIT,  # Visite guidée
    1151: Category.FESTIVAL,  # Festival
    36: Category.EXHIBITION,  # Exposition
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
