"""Le Rex: https://www.lerextoulouse.com.

The programme is a single page, with one block per concert or club night::

    <li class="concert">
      <a href="https://www.lerextoulouse.com/fr/programmation/a2h/"><span class="infos">
        <span class="date_list">ven 5 mars 2027 - 19H30</span>
        <span class="artiste">A2H <span class="styles_list">(hip-hop|rap)</span></span>
      </span></a>
    </li>

A festival has two dates: "Du jeu 4 février 2027 - 23H00", "Au dim 7 février 2027 - 05H30".
"""

from collections.abc import Sequence
from datetime import datetime

from bs4 import BeautifulSoup, Tag

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.french import parse_date
from agenda_toulouse.models import PARIS, Category, Event, PeriodEvent, TimedEvent, Venue
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "le-rex",
        "name": "Le Rex",
        "address": "15 avenue Honoré Serres, 31000 Toulouse",
        "latitude": 43.6120,
        "longitude": 1.4383,
        "website": "https://www.lerextoulouse.com",
    }
)
PROGRAMME = "https://www.lerextoulouse.com/fr/programmation/"


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the programme."""
    return read_programme(client.get(PROGRAMME).text)


def read_programme(page: str) -> list[TimedEvent | PeriodEvent]:
    """Read the concerts and club nights.

    Raises:
        ValueError: If there is none, which means that the page has changed.
    """
    blocks = BeautifulSoup(page, "html.parser").select("li.concert")
    if not blocks:
        msg = "No concert found on the page"
        raise ValueError(msg)
    return [_read_concert(block) for block in blocks]


def _read_concert(block: Tag) -> TimedEvent | PeriodEvent:
    # Without one of these elements, the page has changed: the unpacking fails.
    [artist] = block.select(".artiste")
    [link] = block.select(".infosW > a")
    for style in artist.select(".styles_list"):
        style.decompose()
    facts = {
        "venue": VENUE.slug,
        "title": artist.get_text(strip=True),
        "category": Category.CONCERT,
        "url": link["href"],
    }
    dates = [_read_date(text.get_text()) for text in block.select(".date_list")]
    if len(dates) == 1:
        return TimedEvent.model_validate(facts | {"starts_at": dates[0]})
    first, last = dates
    return PeriodEvent.model_validate(facts | {"first_day": first.date(), "last_day": last.date()})


def _read_date(text: str) -> datetime:
    day, hour = text.split(" - ")
    return datetime.combine(parse_date(day), datetime.strptime(hour.strip(), "%HH%M").time(), PARIS)


COLLECTOR = Collector(venue=VENUE, collect=collect)
