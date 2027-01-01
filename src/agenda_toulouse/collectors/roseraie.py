"""Comédie de la Roseraie: https://comediedelaroseraie.fr.

The programme has one block per show, without the times::

    <div class="ddr-show-cell" data-genre="stand-up seul-en-scene" data-offsite="1">
      <a class="ddr-card-titlelink" href="https://comediedelaroseraie.fr/spectacles/…">
        <h3>20 ans après !</h3>
      </a>
    </div>

The times are in the API, where the title of each performance is such as
"20 ans après ! — 15 avril 2027 · 20h00".
"""

import html
from collections.abc import Iterator, Sequence
from datetime import datetime

from bs4 import BeautifulSoup

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.french import parse_date
from agenda_toulouse.models import PARIS, Category, Event, TimedEvent, Venue
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "comedie-de-la-roseraie",
        "name": "Comédie de la Roseraie",
        "address": "156 bis avenue de Lavaur, 31500 Toulouse",
        "latitude": 43.6212,
        "longitude": 1.4676,
        "website": "https://comediedelaroseraie.fr",
    }
)
PROGRAMME = "https://comediedelaroseraie.fr/spectacles/"
API = "https://comediedelaroseraie.fr/wp-json/wp/v2/representation"

# The other genres (comedies, tales, shows for children) are plays.
COMEDY_GENRES = {"humour", "one-man-show", "one-woman-show", "seul-en-scene", "stand-up"}


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the performances to come, except those given in other towns."""
    shows = read_shows(client.get(PROGRAMME).text)
    today = datetime.now(PARIS).date()
    return [
        TimedEvent.model_validate(
            {"venue": VENUE.slug, "title": title, "starts_at": starts_at} | shows[title]
        )
        for title, starts_at in _read_performances(client)
        # A show missing from the programme is over, or given elsewhere.
        if title in shows and starts_at.date() >= today
    ]


def read_shows(page: str) -> dict[str, dict[str, object]]:
    """Return the link and the category of each show of the programme, by title.

    Raises:
        ValueError: If there is no show, which means that the page has changed.
    """
    shows: dict[str, dict[str, object]] = {}
    for block in BeautifulSoup(page, "html.parser").select(".ddr-show-cell:not([data-offsite])"):
        [link] = block.select("a.ddr-card-titlelink")
        genres = set(str(block["data-genre"]).split())
        category = Category.COMEDY if genres & COMEDY_GENRES else Category.THEATRE
        shows[link.get_text(strip=True)] = {"url": link["href"], "category": category}
    if not shows:
        msg = "No show found on the page"
        raise ValueError(msg)
    return shows


def _read_performances(client: PoliteClient) -> Iterator[tuple[str, datetime]]:
    page_number = 1
    total_pages = 1
    while page_number <= total_pages:
        answer = client.get(API, {"per_page": 100, "page": page_number, "_fields": "title"})
        for performance in answer.json():
            text = html.unescape(performance["title"]["rendered"])
            title, _, when = text.rpartition(" — ")
            # The oldest titles have another format, without this dot.
            if "·" in when:
                day, hour = when.split(" · ")
                start = datetime.strptime(hour, "%Hh%M").time()
                yield title, datetime.combine(parse_date(day), start, PARIS)
        total_pages = int(answer.headers["X-WP-TotalPages"])
        page_number += 1


COLLECTOR = Collector(venue=VENUE, collect=collect)
