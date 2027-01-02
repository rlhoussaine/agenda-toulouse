"""Salle Nougaro: https://sallenougaro.com.

The programme is a single page, with one block per performance::

    <div class="next_events_item annule complet1 dernieresplaces">
      <div class="categ"><li>Théâtre</li></div>
      <div class="date_in_single">mardi 12 janvier 2027 • 20h30</div>
      <h3><a href="https://sallenougaro.com/spectacle/…">L'art d'avoir…</a></h3>
    </div>

A final "1" turns a class on: ``complet1`` is sold out, ``dernieresplaces1``
has few seats left, ``annule1`` is cancelled.
"""

from collections.abc import Sequence
from datetime import datetime

from bs4 import BeautifulSoup, Tag

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.french import parse_date
from agenda_toulouse.models import PARIS, Category, Event, Seats, TimedEvent, Venue
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "salle-nougaro",
        "name": "Salle Nougaro",
        "address": "20 chemin de Garric, 31200 Toulouse",
        "latitude": 43.6212,
        "longitude": 1.4082,
        "website": "https://sallenougaro.com",
    }
)
PROGRAMME = "https://sallenougaro.com/programmation/"

# It is a concert hall: all other genres (jazz, chanson...) are concerts.
CATEGORY_BY_GENRE = {
    "Théâtre": Category.THEATRE,
    "Humour": Category.COMEDY,
    "Projection": Category.CINEMA,
    "Jeune public": Category.OTHER,
}
SEATS_BY_CLASS = {"complet1": Seats.SOLD_OUT, "dernieresplaces1": Seats.FEW_LEFT}


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the programme, one event per performance."""
    return read_programme(client.get(PROGRAMME).text)


def read_programme(page: str) -> list[TimedEvent]:
    """Read the performances of the programme, except the cancelled ones.

    Raises:
        ValueError: If the list is missing, which means that the page has changed.
    """
    programme = BeautifulSoup(page, "html.parser").select_one(".next_events_holder")
    if programme is None:
        msg = "No programme found on the page"
        raise ValueError(msg)
    return [
        _read_performance(block) for block in programme.select(".next_events_item:not(.annule1)")
    ]


def _read_performance(block: Tag) -> TimedEvent:
    # Without one of these elements, the page has changed: the unpacking fails.
    [link] = block.select("h3 a")
    [when] = block.select(".infos .date_in_single")
    day, hour = when.get_text().split("•")
    time = datetime.strptime(hour.strip(), "%Hh%M").time()
    return TimedEvent.model_validate(
        {
            "venue": VENUE.slug,
            "title": link.get_text(strip=True),
            "category": _find_category(
                [genre.get_text(strip=True) for genre in block.select(".categ li")]
            ),
            "url": link["href"],
            "starts_at": datetime.combine(parse_date(day), time, PARIS),
            "seats": next(
                (seats for name, seats in SEATS_BY_CLASS.items() if name in block["class"]), None
            ),
        }
    )


def _find_category(genres: list[str]) -> Category:
    for genre, category in CATEGORY_BY_GENRE.items():
        if genre in genres:
            return category
    return Category.CONCERT


COLLECTOR = Collector(venue=VENUE, collect=collect)
