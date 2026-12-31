"""Quai des Savoirs, science centre: https://quaidessavoirs.toulouse-metropole.fr."""

from collections.abc import Sequence

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import Category, Event, Venue
from agenda_toulouse.readers.toulouse_city import read_events
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "quai-des-savoirs",
        "name": "Quai des Savoirs",
        "address": "Allée Matilda, 31000 Toulouse",
        "latitude": 43.5947,
        "longitude": 1.4511,
        "website": "https://quaidessavoirs.toulouse-metropole.fr",
    }
)

# Identifiers used by the website.
PLACE = 227
CATEGORY_BY_TYPE = {
    264038: Category.WORKSHOP,  # Ateliers et animations
    344764: Category.EXHIBITION,  # Expositions
    404931: Category.FESTIVAL,  # Festivals
    379659: Category.VISIT,  # Visites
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
