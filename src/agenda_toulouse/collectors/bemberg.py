"""Fondation Bemberg: https://www.fondation-bemberg.fr.

The agenda has several pages (``?page=0``, ``?page=1``...), with one card per
visit, workshop or talk. The link contains the exact time, in seconds since 1970::

    <div class="card-body">
      <div class="subtitle">Visite guidée</div>
      <h3><a href="https://…/agenda/les-incontournables-1h?datetime=1799240400">…</a></h3>
    </div>

The exhibitions are on two other pages::

    <div class="card-body">
      <h3><a href="/expositions/rembrandt-trait-pour-trait">…</a></h3>
      <p>Du Vendredi 02 Avril au Dimanche 25 Juillet 2027</p>
    </div>
"""

from collections.abc import Sequence
from datetime import UTC, datetime
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup, Tag

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.french import read_days
from agenda_toulouse.models import Category, Event, PeriodEvent, TimedEvent, Venue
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
EXHIBITIONS = [
    "https://www.fondation-bemberg.fr/expositions-en-cours",
    "https://www.fondation-bemberg.fr/expositions-venir",
]
MAX_PAGES = 50  # usually 5; stops the reading if the site ignores the page number

CATEGORY_BY_KIND = {
    "Visite guidée": Category.VISIT,
    "Visites flash": Category.VISIT,
    "Activité": Category.WORKSHOP,
    "Conférence": Category.TALK,
}


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the pages of the agenda until an empty one, then the exhibitions.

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
    exhibitions = [read_exhibitions(client.get(url).text) for url in EXHIBITIONS]
    return [*events, *exhibitions[0], *exhibitions[1]]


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


def read_exhibitions(page: str) -> list[PeriodEvent]:
    """Read the exhibitions. There may be none."""
    exhibitions = []
    for card in BeautifulSoup(page, "html.parser").select("article .card-body"):
        [link] = card.select("a[href*='/expositions/']")
        [dates] = card.select("p")
        title = link.get_text(strip=True)
        # The collection is lent to a museum in Paris.
        if "au Grand Palais" in title:
            continue
        days = read_days(dates.get_text())
        exhibitions.append(
            PeriodEvent.model_validate(
                {
                    "venue": VENUE.slug,
                    "title": title,
                    "category": Category.EXHIBITION,
                    "url": urljoin(EXHIBITIONS[0], str(link["href"])),
                    "first_day": days[0],
                    "last_day": days[-1],
                }
            )
        )
    return exhibitions


COLLECTOR = Collector(venue=VENUE, collect=collect)
