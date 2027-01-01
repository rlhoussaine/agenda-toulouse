"""Théâtre de Poche: https://theatredepochetoulouse.fr.

The programme has one page per month, with one column per date. The title of the
show is only written on its poster, so we read it on the page of the show::

    <div class="wp-block-column">
      <h3>19 & 20 février</h3>
      <p>20h30</p>
      <a href="https://theatredepochetoulouse.fr/la-programmation-2/fevrier/…/">…</a>
    </div>
"""

import re
from collections.abc import Sequence
from datetime import date, datetime

from bs4 import BeautifulSoup, Tag

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.french import read_days, read_hour
from agenda_toulouse.models import PARIS, Category, Event, TimedEvent, Venue
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "theatre-de-poche",
        "name": "Théâtre de Poche",
        "address": "10 rue d'El Alamein, 31500 Toulouse",
        "latitude": 43.6204,
        "longitude": 1.4541,
        "website": "https://theatredepochetoulouse.fr",
    }
)
PROGRAMME = "https://theatredepochetoulouse.fr/la-programmation-2/"

_MONTH_PAGE = re.compile(rf"{re.escape(PROGRAMME)}[\w-]+/")


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read every month of the programme, one event per performance."""
    today = datetime.now(PARIS).date()
    months = sorted(set(_MONTH_PAGE.findall(client.get(PROGRAMME).text)))
    if not months:
        msg = "No month found on the programme"
        raise ValueError(msg)
    performances = [
        performance
        for month in months
        for performance in read_month(client.get(month).text, today)
        if performance[1].date() >= today
    ]
    titles = {
        link: read_title(client.get(link).text) for link in {link for link, _ in performances}
    }
    return [
        TimedEvent.model_validate(
            {
                "venue": VENUE.slug,
                "title": titles[link],
                "category": Category.THEATRE,
                "url": link,
                "starts_at": starts_at,
            }
        )
        for link, starts_at in performances
    ]


def read_month(page: str, today: date) -> list[tuple[str, datetime]]:
    """Return the page of the show and the start of each performance of a month.

    Dates without a link are skipped: nothing but the poster names the show.
    """
    return [
        performance
        for column in BeautifulSoup(page, "html.parser").select(".wp-block-column:has(h3)")
        for performance in _read_column(column, today)
    ]


def _read_column(column: Tag, today: date) -> list[tuple[str, datetime]]:
    days, hour = column.select_one("h3"), column.select_one("h3 + p")
    link = column.select_one(f"a[href^='{PROGRAMME}']")
    start = read_hour(f"à {hour.get_text(strip=True)}") if hour else None
    if days is None or link is None or start is None:
        return []
    return [
        (str(link["href"]), datetime.combine(day, start, PARIS))
        for day in _read_days(days.get_text(), today)
    ]


def _read_days(text: str, today: date) -> list[date]:
    """Read days without year: the closest ones to today are the right ones."""
    years = (today.year - 1, today.year, today.year + 1)
    return min(
        (read_days(f"{text} {year}") for year in years), key=lambda days: abs(days[0] - today)
    )


def read_title(page: str) -> str:
    """Read the title of a show, which ends with the name of the website."""
    [title] = BeautifulSoup(page, "html.parser").select("head title")
    return title.get_text().rpartition(" – ")[0].strip()


COLLECTOR = Collector(venue=VENUE, collect=collect)
