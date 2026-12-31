"""Théâtre de la Cité: https://theatre-cite.com.

The programme lists the shows (``--spectacles``) and what goes with them, such
as talks and visits (``--evenements``)::

    <div class="programmation-grid__item programmation-grid__item--spectacles">
      <a href="https://theatre-cite.com/programmation/2026-2027/spectacle/ivanov/">
        <span class="programmation-grid__item__title__inner">Ivanov</span>
        <div class="spectacle__types__item">Théâtre</div>
      </a>
    </div>

It only gives the first and last days, so the performances are read on the page
of each show. A star marks those reserved for schools::

    <div class="spectacle__representations__item">
      <div class="spectacle__representations__item__date">Mar. 20 avril 2027</div>
      <div class="spectacle__representations__item__heure">19h30</div>
    </div>

The legal notice allows links to the site, but not "deep" ones (to an inner
page). Events therefore link to the home page.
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
        "slug": "theatre-de-la-cite",
        "name": "Théâtre de la Cité",
        "address": "1 rue Pierre Baudis, 31000 Toulouse",
        "latitude": 43.6040,
        "longitude": 1.4498,
        "website": "https://theatre-cite.com",
    }
)
PROGRAMME = "https://theatre-cite.com/programmation/"

# A show can have several types: the first one found, in this order, wins.
CATEGORY_BY_TYPE = {
    "Danse": Category.DANCE,
    "Théâtre": Category.THEATRE,
    "Musique": Category.CONCERT,
}
# The other events are recognised by their title.
CATEGORY_BY_TITLE = {
    "visite": Category.VISIT,
    "bord de scène": Category.TALK,
    "préambule": Category.TALK,
    "conférence": Category.TALK,
}


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the programme, then the page of each show."""
    return [
        event
        for url, title, category in read_programme(client.get(PROGRAMME).text)
        for event in read_performances(client.get(url).text, title, category)
    ]


def read_programme(page: str) -> list[tuple[str, str, Category]]:
    """Read the page address, the title and the category of each show.

    Raises:
        ValueError: If there is no show, which means that the page has changed.
    """
    shows = BeautifulSoup(page, "html.parser").select(
        ".programmation-grid__item--spectacles, .programmation-grid__item--evenements"
    )
    if not shows:
        msg = "No show found on the page"
        raise ValueError(msg)
    return [_read_show(show) for show in shows]


def _read_show(show: Tag) -> tuple[str, str, Category]:
    # Without one of these elements, the page has changed: the unpacking fails.
    [link] = show.select("a[href]")
    [title_tag] = show.select(".programmation-grid__item__title__inner")
    title = " ".join(title_tag.get_text().split())
    if "programmation-grid__item--spectacles" in show.get_attribute_list("class"):
        types = [tag.get_text(strip=True) for tag in show.select(".spectacle__types__item")]
        category = _find_category(CATEGORY_BY_TYPE, types)
    else:
        category = _find_category(CATEGORY_BY_TITLE, title.lower())
    return str(link["href"]), title, category


def _find_category(categories: dict[str, Category], where: list[str] | str) -> Category:
    for key, category in categories.items():
        if key in where:
            return category
    return Category.OTHER


def read_performances(page: str, title: str, category: Category) -> list[Event]:
    """Read the performances open to everyone, unless the show is in another theatre."""
    soup = BeautifulSoup(page, "html.parser")
    information = [
        line.strip().lower()
        for block in soup.select(".spectacle__informations__content__line")
        for line in block.get_text().splitlines()
    ]
    if any(line.startswith("au théâtre") for line in information):
        return []
    return [
        _read_performance(block, title, category)
        for block in soup.select(".spectacle__representations__item:not(.is-billeterie)")
        if "*" not in block.get_text()
    ]


def _read_performance(block: Tag, title: str, category: Category) -> Event:
    [day_tag] = block.select(".spectacle__representations__item__date")
    day = parse_date(day_tag.get_text())
    facts = {"venue": VENUE.slug, "title": title, "category": category, "url": VENUE.website}
    hour = block.select_one(".spectacle__representations__item__heure")
    if hour is None:  # A talk "after the show" has no time.
        return PeriodEvent.model_validate({**facts, "first_day": day, "last_day": day})
    time = datetime.strptime(hour.get_text(strip=True), "%Hh%M").time()
    return TimedEvent.model_validate({**facts, "starts_at": datetime.combine(day, time, PARIS)})


COLLECTOR = Collector(venue=VENUE, collect=collect)
