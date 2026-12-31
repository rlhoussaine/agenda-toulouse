"""Théâtre Le Fil à Plomb: https://theatrelefilaplomb.fr.

Two pages list the shows, for everyone and for children. The dates are part of
the title of each link, written by hand::

    <blockquote><p><a href="https://…">Le Bazar à Tatie – Du mardi 29 au jeudi
    31 décembre 2026 à 15h30 + Le mercredi 30 décembre 2026 à 10h</a></p></blockquote>
"""

import logging
import re
from collections.abc import Sequence
from datetime import datetime

from bs4 import BeautifulSoup

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.french import read_days, read_hour
from agenda_toulouse.models import PARIS, Category, Event, TimedEvent, Venue
from agenda_toulouse.web import PoliteClient

logger = logging.getLogger(__name__)

VENUE = Venue.model_validate(
    {
        "slug": "le-fil-a-plomb",
        "name": "Théâtre Le Fil à Plomb",
        "address": "30 rue de la Chaîne, 31000 Toulouse",
        "latitude": 43.6094,
        "longitude": 1.4392,
        "website": "https://theatrelefilaplomb.fr",
    }
)
PROGRAMMES = [
    "https://theatrelefilaplomb.fr/programmation-tout-public/",
    "https://theatrelefilaplomb.fr/programmation-jeune-public/",
]

# The dates start at " – Du jeudi 07…", " – Le lundi 14…" or " – Les mercredis 18…".
TITLE_AND_DATES = re.compile(r"(?P<title>.+?) – (?P<dates>(?:Du|Le|Les) \w+ \d.+)")


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read both programmes."""
    return [event for url in PROGRAMMES for event in read_programme(client.get(url).text)]


def read_programme(page: str) -> list[TimedEvent]:
    """Read the performances of a programme.

    As the titles are written by hand, one that cannot be read is only logged.

    Raises:
        ValueError: If no title can be read, which means that the page has changed.
    """
    events: list[TimedEvent] = []
    for link in BeautifulSoup(page, "html.parser").select("blockquote a"):
        text = " ".join(link.get_text().split())
        try:
            events += _read_show(text, str(link["href"]))
        except ValueError as error:
            logger.warning("Skipped, dates not understood: %s (%s)", text, error)
    if not events:
        msg = "No show found on the page"
        raise ValueError(msg)
    return events


def _read_show(text: str, url: str) -> list[TimedEvent]:
    match = TITLE_AND_DATES.fullmatch(text)
    if match is None:
        msg = "no date after the title"
        raise ValueError(msg)
    events = []
    for dates in match["dates"].split("+"):
        hour = read_hour(dates)
        if hour is None:
            msg = "no time after the dates"
            raise ValueError(msg)
        events += [
            TimedEvent.model_validate(
                {
                    "venue": VENUE.slug,
                    "title": match["title"],
                    "category": Category.THEATRE,
                    "url": url,
                    "starts_at": datetime.combine(day, hour, PARIS),
                }
            )
            for day in read_days(dates)
        ]
    return events


COLLECTOR = Collector(venue=VENUE, collect=collect)
