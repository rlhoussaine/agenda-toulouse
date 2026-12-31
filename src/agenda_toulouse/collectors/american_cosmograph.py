"""American Cosmograph: https://www.american-cosmograph.fr.

One page per week of cinema (from Thursday to Wednesday), with one block per day::

    <a class="seance-next" href="/component/progseances/?…week=2027-01-07">…</a>
    <div class="progseances-daypane" id="day-2026-12-31">
      <li class="progseances-thumb">
        <p class="horaire_debut">Début du film : <strong>11h00</strong></p>
        <h3 class="filmTitle"><a href="/roma-elastica.html">ROMA ELASTICA</a></h3>
      </li>
    </div>
"""

from collections.abc import Sequence
from datetime import datetime
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import PARIS, Category, Event, TimedEvent, Venue
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "american-cosmograph",
        "name": "American Cosmograph",
        "address": "24 rue Montardy, 31000 Toulouse",
        "latitude": 43.6040,
        "longitude": 1.4468,
        "website": "https://www.american-cosmograph.fr",
    }
)
FIRST_WEEK = "https://www.american-cosmograph.fr/les-horaires.html"


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the weeks one after the other, until one has no screening yet."""
    events: list[TimedEvent] = []
    url: str | None = FIRST_WEEK
    while url:
        screenings, url = read_week(client.get(url).text)
        if not screenings:
            break
        events += screenings
    return events


def read_week(page: str) -> tuple[list[TimedEvent], str | None]:
    """Read the screenings of a week, and the address of the next week.

    Raises:
        ValueError: If there is no day, which means that the page has changed.
    """
    soup = BeautifulSoup(page, "html.parser")
    days = soup.select(".progseances-daypane")
    if not days:
        msg = "No day found on the page"
        raise ValueError(msg)
    screenings = []
    for day in days:
        date = str(day["id"]).removeprefix("day-")
        for block in day.select(".progseances-thumb"):
            # Without one of these elements, the page has changed: the unpacking fails.
            [link] = block.select(".filmTitle a")
            [start] = block.select(".horaire_debut strong")
            starts_at = datetime.strptime(f"{date} {start.get_text(strip=True)}", "%Y-%m-%d %Hh%M")
            screenings.append(
                TimedEvent.model_validate(
                    {
                        "venue": VENUE.slug,
                        "title": link.get_text(strip=True),
                        "category": Category.CINEMA,
                        "url": urljoin(FIRST_WEEK, str(link["href"])),
                        "starts_at": starts_at.replace(tzinfo=PARIS),
                    }
                )
            )
    following = soup.select_one("a.seance-next")
    return screenings, urljoin(FIRST_WEEK, str(following["href"])) if following else None


COLLECTOR = Collector(venue=VENUE, collect=collect)
