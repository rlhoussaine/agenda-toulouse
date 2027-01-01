"""Church Saint-Exupère: cantatas by the Ensemble Baroque de Toulouse.

They are on https://www.baroquetoulouse.com/agenda/, one block per event::

    <a class="wpem-event-action-url" href="https://www.baroquetoulouse.com/évènement/…/">
      <h3 class="wpem-heading-text">Cantate Sans Filet BWV 101</h3>
      <span class="wpem-event-date-time-text">25-04-2027 à 17:00</span>
      <span class="wpem-event-location-text">Eglise Saint-Exupère</span>
    </a>

Some dates also have an end: "17-05-2026 à 17:00 - 17-05-2026 à 19:30". The page
also has past events and a festival in other places.
"""

from collections.abc import Sequence
from datetime import date, datetime

from bs4 import BeautifulSoup, Tag

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import PARIS, Category, Event, TimedEvent, Venue
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "eglise-saint-exupere",
        "name": "Église Saint-Exupère",
        "address": "33 allées Jules Guesde, 31400 Toulouse",
        "latitude": 43.5941,
        "longitude": 1.4486,
        "website": "https://www.baroquetoulouse.com/agenda/",
    }
)


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the next cantatas."""
    return read_agenda(client.get(str(VENUE.website)).text, datetime.now(PARIS).date())


def read_agenda(page: str, today: date) -> list[TimedEvent]:
    """Read the events of the church from today onwards.

    Raises:
        ValueError: If there is no event, which means that the page has changed.
    """
    blocks = BeautifulSoup(page, "html.parser").select("a.wpem-event-action-url")
    if not blocks:
        msg = "No event found on the page"
        raise ValueError(msg)
    events = [
        _read_event(block)
        for block in blocks
        if "Saint-Exupère" in _read(block, ".wpem-event-location-text")
    ]
    return [event for event in events if event.starts_at.date() >= today]


def _read_event(block: Tag) -> TimedEvent:
    start, *_ = _read(block, ".wpem-event-date-time-text").split(" - ")
    return TimedEvent.model_validate(
        {
            "venue": VENUE.slug,
            "title": f"{_read(block, '.wpem-heading-text')} – Ensemble Baroque de Toulouse",
            "category": Category.CONCERT,
            "url": block["href"],
            "starts_at": datetime.strptime(start, "%d-%m-%Y à %H:%M").replace(tzinfo=PARIS),
        }
    )


def _read(block: Tag, selector: str) -> str:
    return " ".join(block.select(selector)[0].get_text().split())


COLLECTOR = Collector(venue=VENUE, collect=collect)
