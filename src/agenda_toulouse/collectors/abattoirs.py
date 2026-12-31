"""Les Abattoirs, Musée - Frac Occitanie: https://www.lesabattoirs.org.

Each page contains its data in JSON, in a script. The exhibitions::

    window.expositions = [
        {
            "titre": "Joan Miró",
            "url": "https://…",
            "date": '<time datetime="2026-10-03">Du 3 octobre 2026 au 7 mars 2027</time>',
        }
    ]

and the agenda, where a regular visit only shows its next day::

    window.agenda = [
        {
            "titre": "Visite guidée en LSF",
            "url": "https://…",
            "date": '<time datetime="2027-01-10">Dimanche 10 janvier 2027 à 14h30</time>',
            "type": ["Visite guidée"],
        }
    ]
"""

import json
from collections.abc import Sequence
from datetime import date, datetime
from typing import Any

from bs4 import BeautifulSoup

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.french import read_days, read_hour
from agenda_toulouse.models import PARIS, Category, Event, PeriodEvent, TimedEvent, Venue
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "les-abattoirs",
        "name": "Les Abattoirs",
        "address": "76 allées Charles de Fitte, 31300 Toulouse",
        "latitude": 43.6007,
        "longitude": 1.4290,
        "website": "https://www.lesabattoirs.org",
    }
)
EXHIBITIONS = [
    "https://www.lesabattoirs.org/expositions-presente-aux-abattoirs/",
    "https://www.lesabattoirs.org/expositions-avenir-aux-abattoirs/",
]
AGENDA = "https://www.lesabattoirs.org/agenda-a-venir/"

# An event can have several types: the first one found, in this order, wins.
CATEGORY_BY_TYPE = {
    "Ateliers": Category.WORKSHOP,
    "Visite guidée": Category.VISIT,
    "Conférence": Category.TALK,
    "Rencontre": Category.TALK,
}


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the exhibitions, then the agenda."""
    exhibitions = [read_exhibitions(client.get(url).text) for url in EXHIBITIONS]
    return [*exhibitions[0], *exhibitions[1], *read_agenda(client.get(AGENDA).text)]


def read_exhibitions(page: str) -> list[Event]:
    """Read the exhibitions. There may be none."""
    return [_read_event(item, Category.EXHIBITION) for item in _read_data(page, "expositions")]


def read_agenda(page: str) -> list[Event]:
    """Read the visits, workshops and talks. There may be none."""
    return [
        _read_event(
            item,
            next(
                (category for name, category in CATEGORY_BY_TYPE.items() if name in item["type"]),
                Category.OTHER,
            ),
        )
        for item in _read_data(page, "agenda")
    ]


def _read_data(page: str, name: str) -> list[dict[str, Any]]:
    # Without this script, the page has changed: the unpacking fails.
    _, data = page.split(f"window.{name} = ")
    items, _ = json.JSONDecoder().raw_decode(data)
    return items


def _read_event(item: dict[str, Any], category: Category) -> Event:
    [tag] = BeautifulSoup(item["date"], "html.parser").select("time")
    facts = {
        "venue": VENUE.slug,
        "title": item["titre"],
        "category": category,
        "url": item["url"],
    }
    sentence = tag.get_text()
    days = read_days(sentence)
    # The attribute is safer than the sentence, which sometimes has a wrong year.
    first_day = date.fromisoformat(str(tag["datetime"]))
    hour = read_hour(sentence)
    if len(days) == 1 and hour:
        starts_at = datetime.combine(first_day, hour, PARIS)
        return TimedEvent.model_validate({**facts, "starts_at": starts_at})
    last_day = days[-1] if len(days) > 1 else first_day
    return PeriodEvent.model_validate({**facts, "first_day": first_day, "last_day": last_day})


COLLECTOR = Collector(venue=VENUE, collect=collect)
