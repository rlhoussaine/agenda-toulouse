"""Conservatory of Toulouse and its stages: https://conservatoire.toulouse.fr.

The website gives the concerts of the students and teachers, in the conservatory
and in other places. This file has one collector per place without its own website.
It is made like those of the opera and the museums: see ``readers/toulouse_city.py``.

Other musicians also play at Saint-Pierre-des-Cuisines: their concerts are in the
agenda of the city.
"""

from collections.abc import Sequence
from functools import partial

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import Category, Event, TimedEvent, Venue
from agenda_toulouse.readers import city_agenda
from agenda_toulouse.readers.toulouse_city import read_events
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


def collect_saint_pierre(client: PoliteClient) -> Sequence[Event]:
    """Read the concerts of the conservatory, then those of other musicians."""
    _, (place, slug, *_), _ = PLACES
    events = list(collect(client, place=place, slug=slug))
    # The agenda of the city repeats those of the conservatory, at the same time.
    taken = {event.starts_at for event in events if isinstance(event, TimedEvent)}
    for event in city_agenda.read_events(
        client, venue=slug, search="cuisines", places={"Auditorium Saint-Pierre des Cuisines"}
    ):
        if isinstance(event, TimedEvent) and event.starts_at not in taken:
            taken.add(event.starts_at)
            events.append(event)
    return events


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
        collect=(
            collect_saint_pierre
            if slug == "saint-pierre-des-cuisines"
            else partial(collect, place=place, slug=slug)
        ),
    )
    for place, slug, name, address, latitude, longitude in PLACES
]
