"""Utopia Borderouge: https://toulouse.cinemas-utopia.org.

The timetable is a single page, with one block per screening. The date is only in a
class, because the page shows one day at a time::

    <div class="horaire_complet_container tous horaire_2026-12-31_date">
      <div class="horaire_complet_inner_right">
        <div>11:30</div>
        <div class="titre_horaire"><a href="/film?id=14832"><b title="Le Noël…">…</b></a></div>
      </div>
    </div>
"""

import re
from collections.abc import Sequence
from datetime import datetime
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import PARIS, Category, Event, TimedEvent, Venue
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "utopia-borderouge",
        "name": "Utopia Borderouge",
        "address": "59 avenue Maurice Bourgès-Maunoury, 31200 Toulouse",
        "latitude": 43.6397,
        "longitude": 1.4522,
        "website": "https://toulouse.cinemas-utopia.org",
    }
)
# The timetable of the other Utopia, in Tournefeuille, is on another page.
TIMETABLE = "https://toulouse.cinemas-utopia.org/horaires/"


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the timetable, one event per screening."""
    return read_timetable(client.get(TIMETABLE).text)


def read_timetable(page: str) -> list[TimedEvent]:
    """Read the screenings of the timetable.

    Raises:
        ValueError: If there is none, which means that the page has changed.
    """
    blocks = BeautifulSoup(page, "html.parser").select(".horaire_complet_container")
    if not blocks:
        msg = "No screening found on the page"
        raise ValueError(msg)
    return [_read_screening(block) for block in blocks]


def _read_screening(block: Tag) -> TimedEvent:
    # Without one of these elements, the page has changed: the unpacking fails.
    [date] = re.findall(r"horaire_(\d{4}-\d{2}-\d{2})_date", " ".join(block["class"]))
    [start] = block.select(".horaire_complet_inner_right > div:first-child")
    [link] = block.select(".titre_horaire a")
    [title] = link.select("b[title]")  # the visible text is cut when it is long
    starts_at = datetime.strptime(f"{date} {start.get_text(strip=True)}", "%Y-%m-%d %H:%M")
    return TimedEvent.model_validate(
        {
            "venue": VENUE.slug,
            "title": title["title"],
            "category": Category.CINEMA,
            "url": urljoin(TIMETABLE, str(link["href"])),
            "starts_at": starts_at.replace(tzinfo=PARIS),
        }
    )


COLLECTOR = Collector(venue=VENUE, collect=collect)
