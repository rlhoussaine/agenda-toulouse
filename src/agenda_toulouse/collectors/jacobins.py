"""Couvent des Jacobins, monument: https://jacobins.toulouse.fr."""

from collections.abc import Sequence

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import Category, Event, Venue
from agenda_toulouse.readers.toulouse_city import read_events
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "couvent-des-jacobins",
        "name": "Couvent des Jacobins",
        "address": "Place des Jacobins, 31000 Toulouse",
        "latitude": 43.6033,
        "longitude": 1.4408,
        "website": "https://jacobins.toulouse.fr",
    }
)

# Identifiers used by the website.
PLACE = 19
CATEGORY_BY_TYPE = {
    24: Category.WORKSHOP,  # Atelier - Animation
    20: Category.VISIT,  # Visite guidée
    1120: Category.CONCERT,  # Concert
    22: Category.OTHER,  # Insolite
    1071: Category.OTHER,  # Grand rendez-vous
    1097: Category.FESTIVAL,  # Festival
    1173: Category.EXHIBITION,  # Exposition
}


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the events given in the convent."""
    return read_events(
        client,
        str(VENUE.website),
        venue=VENUE.slug,
        place=PLACE,
        category_by_type=CATEGORY_BY_TYPE,
    )


COLLECTOR = Collector(venue=VENUE, collect=collect)
