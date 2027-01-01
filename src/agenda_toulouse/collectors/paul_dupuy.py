"""Musée Paul-Dupuy, decorative arts: https://museepauldupuy.toulouse.fr."""

from collections.abc import Sequence

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import Category, Event, Venue
from agenda_toulouse.readers.toulouse_city import read_events
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "musee-paul-dupuy",
        "name": "Musée des Arts Précieux Paul-Dupuy",
        "address": "13 rue de la Pleau, 31000 Toulouse",
        "latitude": 43.5969,
        "longitude": 1.4469,
        "website": "https://museepauldupuy.toulouse.fr",
    }
)

# Identifiers used by the website.
PLACE = "52,54,55,57"
CATEGORY_BY_TYPE = {
    14: Category.WORKSHOP,  # Stage - Atelier
    16: Category.VISIT,  # Visite
    21: Category.TALK,  # Conférence
    1092: Category.CINEMA,  # Cinéma - Projection
    17: Category.THEATRE,  # Spectacle
    1042: Category.FESTIVAL,  # Fête - Festival
    18: Category.EXHIBITION,  # Exposition
}


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the events given in the museum, which the website lists four times."""
    return read_events(
        client,
        str(VENUE.website),
        venue=VENUE.slug,
        place=PLACE,
        category_by_type=CATEGORY_BY_TYPE,
    )


COLLECTOR = Collector(venue=VENUE, collect=collect)
