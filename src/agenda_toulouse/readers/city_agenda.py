"""Reader for the agenda of the city hall: https://metropole.toulouse.fr/agenda.

The city runs many places without a website of their own, such as its cultural
centres, and publishes their events there. A search gives one card per event::

    <article class="list__card">
      <h3><a href="/agenda/le-petit-lac">Le petit Lac</a></h3>
      <p class="list__category">Culture</p>
      <span class="list__lieux">Centre culturel Renan</span>
    </article>

The page of the event gives its type and lists its times, with a column per month::

    <p class="info__container-cat">Culture - Spectacle - Musique</p>
    <div class="calendar-sidebar"><table>
      <tr><td><span class="active-date">Janvier 2027</span></td></tr>
      <tr><td>…previous and next…</td></tr>
      <tr><td><ul><li>
        <span class="date">Samedi 30</span> <span class="time">11:00 - 11:45</span>
      </li></ul></td></tr>
    </table></div>
    <div class="field--name-field-chapeau">Jeune public / Cirque / Dès 3 ans</div>

The firewall of the website refuses to give its robots.txt, but it gives these pages
to our robot under its own name. Its legal notice allows links to them.
"""

from collections.abc import Collection, Iterator
from datetime import date, datetime

from bs4 import BeautifulSoup, Tag

from agenda_toulouse.french import parse_date
from agenda_toulouse.models import PARIS, Category, Event, PeriodEvent, TimedEvent
from agenda_toulouse.web import PoliteClient

WEBSITE = "https://metropole.toulouse.fr"
SEARCH = f"{WEBSITE}/agenda"
PAGE_SIZE = 48

# The agenda also has public meetings, sports and markets.
THEMES = {"Culture", "Patrimoine"}

CATEGORY_BY_TYPE = {
    "Cinéma - Projection": Category.CINEMA,
    "Conférence": Category.TALK,
    "Exposition": Category.EXHIBITION,
    "Fête - Festival": Category.FESTIVAL,
    "Stage - Atelier": Category.WORKSHOP,
    "Visite": Category.VISIT,
}
# All the shows have the same type, and so does a show given during a festival: the
# first of these words in the introduction tells which kind it is.
SHOW_TYPES = {"Spectacle", "Spectacle - Musique"}
CATEGORY_BY_WORD = {
    "théâtre": Category.THEATRE,
    "cirque": Category.THEATRE,
    "danse": Category.DANCE,
    "concert": Category.CONCERT,
    "musi": Category.CONCERT,  # Musique, musical
    "variété": Category.CONCERT,
    "cinéma": Category.CINEMA,
}

# An exhibition open on more days than this is one event for the whole period.
MAX_SEPARATE_DAYS = 2
# Above this, the times of any event are opening hours, not performances.
MAX_PERFORMANCES = 60


def read_events(
    client: PoliteClient, *, venue: str, search: str, places: Collection[str]
) -> list[Event]:
    """Read the upcoming cultural events of a venue.

    Args:
        client: HTTP client.
        venue: Slug of the venue.
        search: Words which find the events of the venue.
        places: Names of the venue in the agenda, which are not always written the
            same way. Events elsewhere are not read.

    Returns:
        One event per performance, or per exhibition and festival.
    """
    today = datetime.now(PARIS).date()
    return [
        event
        for link in _find_links(client, search, places)
        for event in read_event(client.get(link).text, venue=venue, url=link, today=today)
    ]


def _find_links(client: PoliteClient, search: str, places: Collection[str]) -> list[str]:
    links: dict[str, None] = {}  # A dictionary, to keep the order.
    page_number = 0
    is_last_page = False
    while not is_last_page:
        answer = client.get(
            SEARCH, {"key": search, "items_per_page": PAGE_SIZE, "page": page_number}
        )
        page = BeautifulSoup(answer.text, "html.parser")
        if not page.select("[name='items_per_page']"):
            msg = "No search form found: the agenda has changed"
            raise ValueError(msg)
        cards = page.select("article.list__card")
        links |= dict.fromkeys(_read_links(cards, places))
        is_last_page = len(cards) < PAGE_SIZE
        page_number += 1
    return list(links)


def _read_links(cards: list[Tag], places: Collection[str]) -> Iterator[str]:
    for card in cards:
        theme = card.select_one(".list__category")
        place = card.select_one(".list__lieux")
        if theme and place and _text(theme) in THEMES and _text(place) in places:
            yield f"{WEBSITE}{card.select('h3 a')[0]['href']}"


def read_event(page: str, *, venue: str, url: str, today: date) -> list[Event]:
    """Read the performances from today onwards on the page of an event.

    Raises:
        ValueError: If there is no date, which means that the page has changed.
    """
    content = BeautifulSoup(page, "html.parser")
    title = _text(content.select("h1.info__container-title")[0])
    starts = _read_starts(content)
    if not starts:
        msg = f"No date found on {url}"
        raise ValueError(msg)
    upcoming = [start for start in starts if start.date() >= today]
    if not upcoming or "[annulé]" in title.lower():
        return []
    category = _find_category(content)
    facts = {"venue": venue, "title": title, "category": category, "url": url}
    if _is_period(category, starts):
        period = {"first_day": starts[0].date(), "last_day": starts[-1].date()}
        return [PeriodEvent.model_validate(facts | period)]
    if category is Category.FESTIVAL:
        facts["category"] = _find_show_category(content)
    return [TimedEvent.model_validate(facts | {"starts_at": start}) for start in upcoming]


def _is_period(category: Category, starts: list[datetime]) -> bool:
    days = {start.date() for start in starts}
    return len(starts) > MAX_PERFORMANCES or (
        category in {Category.EXHIBITION, Category.FESTIVAL} and len(days) > MAX_SEPARATE_DAYS
    )


def _read_starts(content: BeautifulSoup) -> list[datetime]:
    months = content.select(".calendar-sidebar .active-date")
    cells = content.select(".calendar-sidebar td:has(ul)")  # With one list per week.
    return sorted(
        datetime.strptime(_text(hour).split()[0], "%H:%M").replace(
            year=day.year, month=day.month, day=day.day, tzinfo=PARIS
        )
        for month, cell in zip(months, cells, strict=True)
        for line in cell.select("li")
        for hour in line.select(".time")
        for day in [parse_date(f"{_text(line.select('.date')[0])} {_text(month)}")]
    )


def _find_category(content: BeautifulSoup) -> Category:
    _, _, event_type = _text(content.select(".info__container-cat")[0]).partition(" - ")
    if event_type not in SHOW_TYPES:
        return CATEGORY_BY_TYPE.get(event_type, Category.OTHER)
    return _find_show_category(content)


def _find_show_category(content: BeautifulSoup) -> Category:
    introduction = " ".join(map(_text, content.select(".field--name-field-chapeau"))).lower()
    positions = {
        introduction.find(word): category
        for word, category in CATEGORY_BY_WORD.items()
        if word in introduction
    }
    return positions[min(positions)] if positions else Category.THEATRE


def _text(tag: Tag) -> str:
    return " ".join(tag.get_text().split())
