"""Cinémathèque de Toulouse: https://www.lacinemathequedetoulouse.com.

The agenda is a single page, with one block per screening::

    <div class="timetable-item">
      <div class="hidden-xs">
        <div class="timetable-item-start-time">19h00</div>
        Jeudi<br>07 janvier 2027<br> <div class="timetable-item-room">Salle 1</div>
      </div>
      <div class="timetable-item-title"><a href="/programmation/projections/…">…</a></div>
    </div>
"""

from collections.abc import Sequence
from datetime import datetime
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.french import parse_date
from agenda_toulouse.models import PARIS, Category, Event, TimedEvent, Venue
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "cinematheque-de-toulouse",
        "name": "Cinémathèque de Toulouse",
        "address": "69 rue du Taur, 31000 Toulouse",
        "latitude": 43.6071,
        "longitude": 1.4422,
        "website": "https://www.lacinemathequedetoulouse.com",
    }
)
AGENDA = "https://www.lacinemathequedetoulouse.com/programmation/agenda"


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the agenda, one event per screening."""
    return read_agenda(client.get(AGENDA).text)


def read_agenda(page: str) -> list[TimedEvent]:
    """Read the screenings of the agenda.

    Raises:
        ValueError: If the agenda is missing, which means that the page has changed.
    """
    agenda = BeautifulSoup(page, "html.parser").select_one(".cms-container")
    if agenda is None:
        msg = "No agenda found on the page"
        raise ValueError(msg)
    return [_read_screening(block) for block in agenda.select(".timetable-item")]


def _read_screening(block: Tag) -> TimedEvent:
    # Without one of these elements, the page has changed: the unpacking fails.
    [link] = block.select(".timetable-item-title a")
    [start] = block.select(".timetable-item-start-time")
    # The date is the only text placed directly in the block around the time.
    [around] = block.select(".timetable-item-date > .hidden-xs")
    day = " ".join(text.strip() for text in around.find_all(string=True, recursive=False))
    time = datetime.strptime(start.get_text(strip=True), "%Hh%M").time()
    return TimedEvent.model_validate(
        {
            "venue": VENUE.slug,
            "title": " ".join(link.get_text().split()),
            "category": Category.CINEMA,
            "url": urljoin(AGENDA, str(link["href"])),
            "starts_at": datetime.combine(parse_date(day), time, PARIS),
        }
    )


COLLECTOR = Collector(venue=VENUE, collect=collect)
