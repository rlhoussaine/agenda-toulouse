"""Ombres Blanches Internationale, the foreign languages shop of Ombres Blanches.

Robots cannot read the website of the bookshop. So only the events announced by the
Marathon des mots are known: this festival has a page for the whole year, with a block
per event::

    <li><a href="/en-attendant-le-marathon/faire-monde-ensemble">
      <time datetime="2027-01-28T17:30:00.000Z">18:30</time>
      <span>Création littéraire collective</span>
      <h4>Faire monde ensemble</h4>
      <p>Association El Patio</p>
      <div><span>Toulouse, Ombres Blanches Internationale</span></div></a></li>
"""

from collections.abc import Sequence
from datetime import datetime
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import Category, Event, TimedEvent, Venue
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "ombres-blanches-internationale",
        "name": "Ombres Blanches Internationale",
        "address": "13 rue Sainte-Ursule, 31000 Toulouse",
        "latitude": 43.6022,
        "longitude": 1.4421,
        "website": "https://www.ombres-blanches.fr",
        "has_books": True,
    }
)
PROGRAMME = "https://www.lemarathondesmots.com/en-attendant-le-marathon"


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the events of the Marathon des mots at the bookshop."""
    return read_programme(client.get(PROGRAMME).text)


def read_programme(page: str) -> list[Event]:
    """Read the events at the bookshop, among those of the festival.

    Raises:
        ValueError: If there is no event in any place: the page has changed, or the
            season of the festival is over.
    """
    blocks = BeautifulSoup(page, "html.parser").select("li:has(time[datetime])")
    if not blocks:
        msg = f"No event found on {PROGRAMME}"
        raise ValueError(msg)
    return [_read_event(block) for block in blocks if VENUE.name in block.get_text()]


def _read_event(block: Tag) -> TimedEvent:
    # The kind of event comes before its title: "Atelier d'écriture", "Lecture musicale"…
    is_workshop = "atelier" in block.get_text().lower()
    return TimedEvent.model_validate(
        {
            "venue": VENUE.slug,
            "title": " ".join(block.select("h4")[0].get_text().split()),
            "category": Category.WORKSHOP if is_workshop else Category.TALK,
            "url": urljoin(PROGRAMME, str(block.select("a[href]")[0]["href"])),
            "starts_at": datetime.fromisoformat(str(block.select("time")[0]["datetime"])),
        }
    )


COLLECTOR = Collector(venue=VENUE, collect=collect)
