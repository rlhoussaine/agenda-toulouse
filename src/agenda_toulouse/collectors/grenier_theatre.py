"""Grenier Théâtre: https://www.greniertheatre.org.

Each title ends with the date and the time: "Marius – Jeu 18 mars 2027 – 20h30".
"""

import re
from collections.abc import Sequence
from datetime import datetime, time

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import PARIS, Category, Event, TimedEvent, Venue
from agenda_toulouse.readers.the_events_calendar import convert, read_api_events
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "grenier-theatre",
        "name": "Grenier Théâtre",
        "address": "14 impasse de Gramont, 31200 Toulouse",
        "latitude": 43.6314,
        "longitude": 1.4728,
        "website": "https://www.greniertheatre.org",
    }
)

_END_OF_TITLE = re.compile(r" [–-] \w+\.? \d+(?:er)? \S+ \d{4} [–-] (?P<last>.+)$")
_HOUR = re.compile(r"(\d+)h(\d+)?")


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the performances, except the cancelled ones."""
    return [
        performance
        for api_event in read_api_events(client, str(VENUE.website))
        for event in convert(api_event, VENUE.slug, Category.THEATRE)
        if (performance := _clean(event)) is not None
    ]


def _clean(event: Event) -> Event | None:
    """Move the time from the title to its field. Return nothing if it is cancelled.

    The time of the agenda is sometimes left at 8:00: the one of the title is right.
    """
    end = _END_OF_TITLE.search(event.title)
    if end is None or not isinstance(event, TimedEvent):
        return event
    if "annul" in end["last"].lower():
        return None
    title = event.title[: end.start()]
    hour = _HOUR.match(end["last"])
    if hour is None:
        return event.model_copy(update={"title": title})
    start = time(int(hour[1]), int(hour[2] or 0))
    starts_at = datetime.combine(event.starts_at.date(), start, PARIS)
    return event.model_copy(update={"title": title, "starts_at": starts_at})


COLLECTOR = Collector(venue=VENUE, collect=collect)
