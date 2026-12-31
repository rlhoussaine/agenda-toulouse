"""Fondation Bemberg: https://www.fondation-bemberg.fr.

The agenda has several pages (``?page=0``, ``?page=1``...), with one card per
visit, workshop or talk. The link contains the exact time, in seconds since 1970::

    <div class="card-body">
      <div class="subtitle">Visite guidée</div>
      <h3><a href="https://…/agenda/les-incontournables-1h?datetime=1799240400">…</a></h3>
    </div>

Exhibitions are elsewhere on the site and are not read yet.
"""

from collections.abc import Sequence
from datetime import UTC, datetime

import httpx
from bs4 import BeautifulSoup, Tag

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import Category, Event, TimedEvent, Venue
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "fondation-bemberg",
        "name": "Fondation Bemberg",
        "address": "Hôtel d'Assézat, place d'Assézat, 31000 Toulouse",
        "latitude": 43.6001,
        "longitude": 1.4422,
        "website": "https://www.fondation-bemberg.fr",
    }
)
AGENDA = "https://www.fondation-bemberg.fr/agenda?page={page}"
MAX_PAGES = 50  # usually 5; stops the reading if the site ignores the page number

CATEGORY_BY_KIND = {
    "Visite guidée": Category.VISIT,
    "Visites flash": Category.VISIT,
    "Activité": Category.WORKSHOP,
    "Conférence": Category.TALK,
}


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the pages of the agenda until an empty one.

    Raises:
        ValueError: If there is no event at all, which means that the site has changed.
    """
    events: list[TimedEvent] = []
    for page in range(MAX_PAGES):
        new_events = read_agenda(client.get(AGENDA.format(page=page)).text)
        if not new_events:
            break
        events += new_events
    if not events:
        msg = "No event found in the agenda"
        raise ValueError(msg)
    return events


def read_agenda(page: str) -> list[TimedEvent]:
    """Read the dated cards of a page. The first page also has cards without a date."""
    cards = BeautifulSoup(page, "html.parser").select(".card-body:has(a[href*='?datetime='])")
    return [_read_card(card) for card in cards]


def _read_card(card: Tag) -> TimedEvent:
    # Without one of these elements, the page has changed: the unpacking fails.
    [kind] = card.select(".subtitle")
    [link] = card.select("a[href*='?datetime=']")
    url = str(link["href"])
    timestamp = int(httpx.URL(url).params["datetime"])
    return TimedEvent.model_validate(
        {
            "venue": VENUE.slug,
            "title": link.get_text(strip=True),
            "category": CATEGORY_BY_KIND.get(kind.get_text(strip=True), Category.OTHER),
            "url": url,
            "starts_at": datetime.fromtimestamp(timestamp, tz=UTC),
        }
    )


COLLECTOR = Collector(venue=VENUE, collect=collect)
