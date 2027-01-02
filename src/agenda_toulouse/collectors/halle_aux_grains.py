"""Halle aux Grains, concert hall: https://onct.toulouse.fr.

The website belongs to the Orchestre national du Capitole, which lives there. It
gives its own concerts as JSON: see ``readers/toulouse_city.py``. Those of the
other organisers are only on the page of the hall, with one block per concert::

    <div class="wp-block-column">
      <p class="has-gold-color">Grands interprètes</p>
      <p>Avishai Cohen</p>
      <p>Lundi 15 février • 20h</p>
    </div>
"""

import re
from collections.abc import Sequence
from datetime import date, datetime, time
from itertools import product

from bs4 import BeautifulSoup, Tag

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.french import read_days_without_year
from agenda_toulouse.models import PARIS, Category, Event, TimedEvent, Venue
from agenda_toulouse.readers.capitole_tickets import TicketOffice
from agenda_toulouse.readers.toulouse_city import read_events
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "halle-aux-grains",
        "name": "Halle aux Grains",
        "address": "1 place Dupuy, 31000 Toulouse",
        "latitude": 43.6004,
        "longitude": 1.4550,
        "website": "https://onct.toulouse.fr",
    }
)
PROGRAMME = "https://onct.toulouse.fr/la-halle-aux-grains/programmation-halle-aux-grains/"

# Identifiers used by the website. Everything the orchestra gives is a concert.
PLACE = 35
CATEGORY_BY_TYPE = dict.fromkeys((25, 26, 29, 30, 44, 55, 56), Category.CONCERT)

ORCHESTRA = "orchestre national du capitole"
# The other organisers also invite comedians and writers: we do not guess.
CONCERT_ORGANISERS = {
    "crr toulouse",
    "demos",
    "grands interprètes",
    "les clefs de saint-pierre",
    "opus 31",
    "oset",
}


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the concerts of the orchestra, then those of the other organisers."""
    orchestra = read_events(
        client,
        str(VENUE.website),
        venue=VENUE.slug,
        place=PLACE,
        category_by_type=CATEGORY_BY_TYPE,
        ticket_office=TicketOffice(client),
    )
    today = datetime.now(PARIS).date()
    return [*orchestra, *read_programme(client.get(PROGRAMME).text, today)]


def read_programme(page: str, today: date) -> list[TimedEvent]:
    """Read the performances that are not given by the orchestra, from today onwards.

    Raises:
        ValueError: If there is no block, which means that the page has changed.
    """
    organisers = BeautifulSoup(page, "html.parser").select(".wp-block-column > p.has-gold-color")
    if not organisers:
        msg = "No concert found on the page"
        raise ValueError(msg)
    return [
        performance
        for organiser in organisers
        if organiser.get_text(strip=True).lower() != ORCHESTRA
        for performance in _read_block(organiser, today)
        if performance.starts_at.date() >= today
    ]


def _read_block(organiser: Tag, today: date) -> list[TimedEvent]:
    title, when = organiser.find_next_siblings("p", limit=2)
    days, hours = when.get_text().split("•")
    name = organiser.get_text(strip=True).lower()
    return [
        TimedEvent.model_validate(
            {
                "venue": VENUE.slug,
                "title": " ".join(title.get_text().split()),
                "category": Category.CONCERT if name in CONCERT_ORGANISERS else Category.OTHER,
                # The tickets are sold elsewhere: we link to the page of the hall.
                "url": PROGRAMME,
                "starts_at": datetime.combine(day, time(int(hour), int(minute or 0)), PARIS),
            }
        )
        for day, (hour, minute) in product(
            read_days_without_year(days, today), re.findall(r"(\d+)h(\d+)?", hours)
        )
    ]


COLLECTOR = Collector(venue=VENUE, collect=collect)
