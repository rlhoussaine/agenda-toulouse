"""Cinéma ABC: https://abc-toulouse.fr.

One page per day, all linked from the first one. Each film has a block::

    <div class="mediumfilm">
      <a href="/1328-paper-tiger.html" class="title"><h2>Paper tiger</h2></a>
      <div class="sdate">
        <div class="day">Samedi 02</div> <div class="month">janvier 2027</div>
        <a class="session"><div class="stime">16:30</div></a>
      </div>
    </div>
"""

from collections.abc import Sequence
from datetime import datetime
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.french import parse_date
from agenda_toulouse.models import PARIS, Category, Event, TimedEvent, Venue
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "cinema-abc",
        "name": "Cinéma ABC",
        "address": "13 rue Saint-Bernard, 31000 Toulouse",
        "latitude": 43.6090,
        "longitude": 1.4440,
        "website": "https://abc-toulouse.fr",
    }
)
TODAY = "https://abc-toulouse.fr/horaires.html"


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the page of today, then those of the next days."""
    first_page = client.get(TODAY).text
    events = read_day(first_page)
    for url in find_other_days(first_page):
        events += read_day(client.get(url).text)
    return events


def find_other_days(page: str) -> list[str]:
    """Return the addresses of the other days.

    Raises:
        ValueError: If there is none, which means that the page has changed.
    """
    links = BeautifulSoup(page, "html.parser").select('.hdate a[href*="?d="]')
    if not links:
        msg = "No link to the other days found on the page"
        raise ValueError(msg)
    return sorted({urljoin(TODAY, str(link["href"])) for link in links})


def read_day(page: str) -> list[TimedEvent]:
    """Read the screenings of a day. There can be none left in the evening."""
    screenings = []
    for film in BeautifulSoup(page, "html.parser").select(".mediumfilm"):
        # Without this element, the page has changed: the unpacking fails.
        [link] = film.select("a.title")
        for date in film.select(".sdate"):
            day = parse_date(" ".join(text.get_text() for text in date.select(".day, .month")))
            for start in date.select(".stime"):
                time = datetime.strptime(start.get_text(strip=True), "%H:%M").time()
                screenings.append(
                    TimedEvent.model_validate(
                        {
                            "venue": VENUE.slug,
                            "title": link.get_text(strip=True),
                            "category": Category.CINEMA,
                            "url": urljoin(TODAY, str(link["href"])),
                            "starts_at": datetime.combine(day, time, PARIS),
                        }
                    )
                )
    return screenings


COLLECTOR = Collector(venue=VENUE, collect=collect)
