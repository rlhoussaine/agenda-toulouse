"""Halles de la Cartoucherie and its hall La Cabane: https://halles-cartoucherie.fr.

They share one agenda, so this file has one collector for each.
"""

from collections.abc import Sequence

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import Category, Event, Venue
from agenda_toulouse.readers.the_events_calendar import ApiEvent, convert, read_api_events
from agenda_toulouse.web import PoliteClient

LA_CABANE = Venue.model_validate(
    {
        "slug": "la-cabane",
        "name": "La Cabane",
        "address": "16 ter avenue Raymond Badiou, 31300 Toulouse",
        "latitude": 43.5995,
        "longitude": 1.4073,
        "website": "https://halles-cartoucherie.fr",
    }
)
HALLES = Venue.model_validate(
    {
        "slug": "halles-de-la-cartoucherie",
        "name": "Halles de la Cartoucherie",
        "address": "10 place de la Charte des Libertés Communales, 31300 Toulouse",
        "latitude": 43.6017,
        "longitude": 1.4075,
        "website": "https://halles-cartoucherie.fr",
    }
)

# La Cabane gives concerts and stand-up under a single category. The first word
# found in the description tells which one it is.
CATEGORY_BY_WORD = {
    "album": Category.CONCERT,
    "concert": Category.CONCERT,
    "humour": Category.COMEDY,
    "humoriste": Category.COMEDY,
    "stand-up": Category.COMEDY,
}

# The other events of the Halles (matches on a big screen, meals) are not culture.
HALLES_CATEGORIES = {
    "Festival": Category.FESTIVAL,
    "Concert / Spectacle": Category.CONCERT,
    "Rencontre / Conférence": Category.TALK,
    "En famille": Category.OTHER,
}
NOT_CULTURE = {"Sport / Démo", "Food"}


def collect_la_cabane(client: PoliteClient) -> Sequence[Event]:
    """Read the events given in La Cabane."""
    return [
        event
        for api_event in read_api_events(client, str(LA_CABANE.website))
        if _is_in_la_cabane(api_event)
        for event in convert(api_event, LA_CABANE.slug, _find_category(api_event))
    ]


def collect_halles(client: PoliteClient) -> Sequence[Event]:
    """Read the cultural events given elsewhere in the Halles."""
    events: list[Event] = []
    for api_event in read_api_events(client, str(HALLES.website)):
        names = {category.name for category in api_event.categories}
        if _is_in_la_cabane(api_event) or names & NOT_CULTURE:
            continue
        for name, category in HALLES_CATEGORIES.items():
            if name in names:
                events += convert(api_event, HALLES.slug, category)
                break
    return events


def _is_in_la_cabane(api_event: ApiEvent) -> bool:
    return not isinstance(api_event.venue, list) and api_event.venue.venue == LA_CABANE.name


def _find_category(api_event: ApiEvent) -> Category:
    description = api_event.description.lower()
    for word, category in CATEGORY_BY_WORD.items():
        if word in description:
            return category
    return Category.OTHER


COLLECTORS = [
    Collector(venue=LA_CABANE, collect=collect_la_cabane),
    Collector(venue=HALLES, collect=collect_halles),
]
