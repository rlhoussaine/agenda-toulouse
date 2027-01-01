"""Conservatory of Toulouse and its stages: https://conservatoire.toulouse.fr.

The website gives the concerts of the students and teachers, in the conservatory
and in other places. This file has one collector per place without its own website.
It is made like those of the opera and the museums: see ``readers/toulouse_city.py``.

Other musicians also play in these places: see ``readers/visiting_musicians.py``.
"""

from collections.abc import Sequence
from functools import partial

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import Category, Event, Venue
from agenda_toulouse.readers import city_agenda
from agenda_toulouse.readers.toulouse_city import read_events
from agenda_toulouse.readers.visiting_musicians import add_visitors, merge
from agenda_toulouse.web import PoliteClient

WEBSITE = "https://conservatoire.toulouse.fr"

# Identifiers on the website (each room of the conservatory has its own), slug,
# name, address, latitude, longitude.
PLACES = [
    (
        "162,213,214,216,222,229,285",
        "conservatoire",
        "Conservatoire de Toulouse",
        "17 rue Larrey, 31000 Toulouse",
        43.6033,
        1.4384,
    ),
    (
        "143",
        "saint-pierre-des-cuisines",
        "Auditorium Saint-Pierre-des-Cuisines",
        "12 place Saint-Pierre, 31000 Toulouse",
        43.6041,
        1.4355,
    ),
    (
        "148",
        "chapelle-des-carmelites",
        "Chapelle des Carmélites",
        "1 rue de Périgord, 31000 Toulouse",
        43.6073,
        1.4433,
    ),
]

# Identifiers used by the website.
CATEGORY_BY_TYPE = {
    42: Category.THEATRE,  # Théâtre
    48: Category.DANCE,  # Danse
    40: Category.CONCERT,  # Musique
}


def collect(client: PoliteClient, *, place: str, slug: str) -> Sequence[Event]:
    """Read the events of a place, except those reserved for schools."""
    events = read_events(
        client, WEBSITE, venue=slug, place=place, category_by_type=CATEGORY_BY_TYPE
    )
    return [event for event in events if "scolaire" not in event.title.lower()]


def collect_with_visitors(
    client: PoliteClient, *, place: str, slug: str, visited: str
) -> Sequence[Event]:
    """Read the concerts of the conservatory, then those of other musicians."""
    events = collect(client, place=place, slug=slug)
    return add_visitors(events, client, venue=slug, place=visited)


def collect_saint_pierre(client: PoliteClient, *, place: str, slug: str) -> Sequence[Event]:
    """Read the same, and the concerts that only the agenda of the city gives."""
    events = collect_with_visitors(client, place=place, slug=slug, visited="cuisines")
    city_events = city_agenda.read_events(
        client, venue=slug, search="cuisines", places={"Auditorium Saint-Pierre des Cuisines"}
    )
    return merge(events, city_events)


COLLECT_BY_PLACE = {
    "saint-pierre-des-cuisines": collect_saint_pierre,
    "chapelle-des-carmelites": partial(collect_with_visitors, visited="carmélites"),
}

COLLECTORS = [
    Collector(
        venue=Venue.model_validate(
            {
                "slug": slug,
                "name": name,
                "address": address,
                "latitude": latitude,
                "longitude": longitude,
                "website": WEBSITE,
            }
        ),
        collect=partial(COLLECT_BY_PLACE.get(slug, collect), place=place, slug=slug),
    )
    for place, slug, name, address, latitude, longitude in PLACES
]
