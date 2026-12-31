"""Le Metronum, concert hall: https://lemetronum.fr."""

from collections.abc import Sequence

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import Category, Event, Venue
from agenda_toulouse.readers.the_events_calendar import read_events
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "metronum",
        "name": "Le Metronum",
        "address": "2 rond-point Madame-de-Mondonville, 31200 Toulouse",
        "latitude": 43.6414,
        "longitude": 1.4501,
        "website": "https://lemetronum.fr",
    }
)

CATEGORY_BY_GENRE = {
    "Visite": Category.VISIT,
    "Atelier": Category.WORKSHOP,
    "Masterclass": Category.WORKSHOP,
}


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the agenda. Everything is a concert, except the genres above.

    The website often gives the day of a concert without its time.
    """
    return read_events(
        client,
        str(VENUE.website),
        venue=VENUE.slug,
        category=Category.CONCERT,
        category_by_genre=CATEGORY_BY_GENRE,
    )


COLLECTOR = Collector(venue=VENUE, collect=collect)
