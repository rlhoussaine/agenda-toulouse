"""Galerie Le Château d'Eau, photography: https://chateaudeau.toulouse.fr."""

from collections.abc import Sequence

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import Category, Event, Venue
from agenda_toulouse.readers.toulouse_city import read_events
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "chateau-d-eau",
        "name": "Galerie Le Château d'Eau",
        "address": "1 place Laganne, 31300 Toulouse",
        "latitude": 43.5983,
        "longitude": 1.4365,
        "website": "https://chateaudeau.toulouse.fr",
    }
)

# Identifiers used by the website.
PLACE = "152,155"
CATEGORY_BY_TYPE = {
    57: Category.WORKSHOP,  # Atelier - Animation
    24: Category.VISIT,  # Visite guidée
    22: Category.TALK,  # Rencontre
    135: Category.TALK,  # Conférence
    27: Category.CINEMA,  # Projection
    25: Category.CONCERT,  # Concert
    26: Category.THEATRE,  # Spectacle
    104: Category.OTHER,  # Vernissage
    23: Category.OTHER,  # Grand rendez-vous
    21: Category.EXHIBITION,  # Exposition
}


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the events given in the gallery, which the website lists twice."""
    return read_events(
        client,
        str(VENUE.website),
        venue=VENUE.slug,
        place=PLACE,
        category_by_type=CATEGORY_BY_TYPE,
    )


COLLECTOR = Collector(venue=VENUE, collect=collect)
