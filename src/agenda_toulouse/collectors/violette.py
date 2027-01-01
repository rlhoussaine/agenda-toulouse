"""Théâtre de la Violette: https://www.theatredelaviolette.com.

The calendar has one page per month, with one block per day::

    <div class="jour">
      <div class="numero"><span class="jourSem">samedi </span>2</div>
      <div class="calEvent enfants">
        <a href="spectacle.html?id=471&s=3923">
          <span class="eventTime">10h45</span>
          <span class="eventTitle">La banquise aux émotions</span>
        </a>
      </div>
    </div>
"""

from collections.abc import Sequence
from datetime import date, datetime
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import PARIS, Category, Event, TimedEvent, Venue
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "theatre-de-la-violette",
        "name": "Théâtre de la Violette",
        "address": "67 chemin Pujibet, 31200 Toulouse",
        "latitude": 43.6393,
        "longitude": 1.456,
        "website": "https://www.theatredelaviolette.com",
    }
)
CALENDAR = "https://www.theatredelaviolette.com/calendrier.html"


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read every month of the calendar, one event per performance."""
    now = datetime.now(PARIS)
    links = BeautifulSoup(client.get(CALENDAR).text, "html.parser").select("a[href*=voirmois]")
    if not links:
        msg = "No month found on the calendar"
        raise ValueError(msg)
    months = sorted({str(link["href"]).split("=")[-1] for link in links})
    return [
        performance
        for month in months
        for performance in read_month(client.get(CALENDAR, {"voirmois": month}).text, month)
        if performance.starts_at.date() >= now.date()
    ]


def read_month(page: str, month: str) -> list[TimedEvent]:
    """Read the performances of a month such as "2027-01".

    Raises:
        ValueError: If there is no day, which means that the page has changed.
    """
    first_day = date.fromisoformat(f"{month}-01")
    days = BeautifulSoup(page, "html.parser").select(".jour:has(.numero)")
    if not days:
        msg = f"No day found on the page of {month}"
        raise ValueError(msg)
    return [
        _read_performance(block, first_day.replace(day=_read_number(day)))
        for day in days
        for block in day.select(".calEvent")
    ]


def _read_number(day: Tag) -> int:
    [number] = day.select(".numero")
    return int(number.get_text().split()[-1])


def _read_performance(block: Tag, day: date) -> TimedEvent:
    [link] = block.select("a[href]")
    [hour] = block.select(".eventTime")
    [title] = block.select(".eventTitle")
    start = datetime.strptime(hour.get_text(strip=True), "%Hh%M").time()
    return TimedEvent.model_validate(
        {
            "venue": VENUE.slug,
            "title": " ".join(title.get_text().split()),
            "category": Category.THEATRE,
            "url": urljoin(CALENDAR, str(link["href"])),
            "starts_at": datetime.combine(day, start, PARIS),
        }
    )


COLLECTOR = Collector(venue=VENUE, collect=collect)
