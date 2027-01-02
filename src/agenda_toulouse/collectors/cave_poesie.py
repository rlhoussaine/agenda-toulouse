"""Cave Poésie: https://www.cave-poesie.com.

The agenda is a single page, with one block per performance::

    <div class="event all">
      <h4>mercredi 27 janvier 2027</h4>
      <h5>21 h | sans réservation</h5>
      <h2>HYPER DURAS | Clak Compagnie | Théâtre</h2>
      <p class="btn-plus"><a href="https://www.cave-poesie.com/hyper-duras/">…</a></p>
    </div>
"""

import re
from collections.abc import Sequence
from datetime import date, datetime, time

from bs4 import BeautifulSoup, Tag

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.french import parse_date
from agenda_toulouse.models import PARIS, Category, Event, Seats, TimedEvent, Venue
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "cave-poesie",
        "name": "Cave Poésie",
        "address": "71 rue du Taur, 31000 Toulouse",
        "latitude": 43.6072,
        "longitude": 1.4421,
        "website": "https://www.cave-poesie.com",
    }
)
AGENDA = "https://www.cave-poesie.com/agenda/"

# The first word found in the last part of the title, which gives the genre.
CATEGORY_BY_WORD = {
    "atelier": Category.WORKSHOP,
    "stage": Category.WORKSHOP,
    "conférence": Category.TALK,
    "stand-up": Category.COMEDY,
    "one woman show": Category.COMEDY,
    "one man show": Category.COMEDY,
    "humour": Category.COMEDY,
    "concert": Category.CONCERT,
    "chanson": Category.CONCERT,
    "musiques": Category.CONCERT,
    "théâtre": Category.THEATRE,
    "rencontre": Category.TALK,
}

_SOLD_OUT = re.compile(r"^COMPLET\s*[–-]\s*")
_HOUR = re.compile(r"(\d+) ?h(?: ?(\d\d))?")


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the agenda, one event per performance."""
    return read_agenda(client.get(AGENDA).text, datetime.now(PARIS).date())


def read_agenda(page: str, today: date) -> list[TimedEvent]:
    """Read the performances from today onwards.

    Raises:
        ValueError: If there is no block, which means that the page has changed.
    """
    blocks = BeautifulSoup(page, "html.parser").select("div.event")
    if not blocks:
        msg = "No event found on the page"
        raise ValueError(msg)
    performances = [_read_performance(block) for block in blocks]
    return [event for event in performances if event.starts_at.date() >= today]


def _read_performance(block: Tag) -> TimedEvent:
    # Without one of these elements, the page has changed: the unpacking fails.
    [day] = block.select("h4")
    [when] = block.select("h5")
    [heading] = block.select("h2")
    link = block.select_one(".btn-plus a[href^=http]")
    hour = _HOUR.search(when.get_text())
    if hour is None:
        msg = f"No time found in {when.get_text()!r}"
        raise ValueError(msg)
    state = block.select_one(".btn-no-resa")  # "complet" or "entrée libre"
    is_sold_out = state is not None and state.get_text(strip=True).lower() == "complet"
    parts = [" ".join(part.split()) for part in heading.get_text().split("|")]
    return TimedEvent.model_validate(
        {
            "venue": VENUE.slug,
            "title": _SOLD_OUT.sub("", " – ".join(parts[:-1] or parts)),
            "category": _find_category(parts),
            "url": link["href"] if link else AGENDA,
            "starts_at": datetime.combine(
                parse_date(day.get_text()), time(int(hour[1]), int(hour[2] or 0)), PARIS
            ),
            "seats": Seats.SOLD_OUT if is_sold_out else None,
        }
    )


def _find_category(parts: list[str]) -> Category:
    if parts[0].lower().startswith(("atelier", "écrire avec")):
        return Category.WORKSHOP
    genre = " ".join(parts[1:]).lower()
    for word, category in CATEGORY_BY_WORD.items():
        if word in genre:
            return category
    return Category.OTHER


COLLECTOR = Collector(venue=VENUE, collect=collect)
