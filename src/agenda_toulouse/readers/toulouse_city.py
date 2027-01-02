"""Reader for the WordPress websites of the city of Toulouse (opera, museums, libraries).

They publish their events as JSON at ``/wp-json/wp/v2/onct-events``. When an
event has several performances, the API only gives the start of the first one and
the end of the last one: we then read the page of the event, which lists them all.
"""

import html
from collections.abc import Iterator, Mapping
from datetime import date, datetime
from typing import Annotated

from bs4 import BeautifulSoup
from pydantic import AfterValidator, BaseModel, Field

from agenda_toulouse.french import MONTHS
from agenda_toulouse.models import PARIS, Category, Event, PeriodEvent, TimedEvent
from agenda_toulouse.readers.capitole_tickets import TicketOffice
from agenda_toulouse.web import PoliteClient

API_PATH = "/wp-json/wp/v2/onct-events"
API_FIELDS = "link,title,meta,onct-event-type"


# Open every day or almost: one event for the whole period, not one per day.
PERIOD_CATEGORIES = {Category.EXHIBITION, Category.FESTIVAL}


class _Text(BaseModel):
    rendered: str


class _Meta(BaseModel):
    # Start of the first performance and end of the last one, in Unix time.
    # The website also has a "past" field, but it is not kept up to date.
    start: int = Field(alias="onct-event-timestamp")
    end: int = Field(alias="onct-event-end-timestamp")
    # Length of the first performance, in seconds.
    duration: int = Field(alias="onct-event-duration")
    tickets: str | None = Field(alias="onct-event-registration-link", default=None)


def _use_https(link: str) -> str:
    """Some websites still give insecure links to themselves."""
    return link.replace("http://", "https://", 1)


class _ApiShow(BaseModel):
    link: Annotated[str, AfterValidator(_use_https)]
    title: _Text
    meta: _Meta
    types: list[int] = Field(alias="onct-event-type")


def read_events(
    client: PoliteClient,
    website: str,
    *,
    venue: str,
    place: int | str,
    category_by_type: Mapping[int, Category],
    ticket_office: TicketOffice | None = None,
) -> list[Event]:
    """Read the upcoming performances of a website.

    Args:
        client: HTTP client.
        website: Root of the website, such as ``https://example.org``.
        venue: Slug of the venue.
        place: Identifier of the venue on the website, listed at
            ``/wp-json/wp/v2/onct-event-lieu``. Events elsewhere are not read. When
            the website lists a venue several times: ``"162,214"``.
        category_by_type: Category of each event type of the website, listed at
            ``/wp-json/wp/v2/onct-event-type``. When an event has several types,
            the first one of this list wins: exhibitions come last, because a
            visit of an exhibition often has both types.
        ticket_office: Where to read the seats left, if the venue has one that we can read.

    Returns:
        One event per performance, or per exhibition and festival.
    """
    today = datetime.now(PARIS).date()
    events: list[TimedEvent | PeriodEvent] = []
    for show in _read_shows(client, website, place):
        if datetime.fromtimestamp(show.meta.end, PARIS).date() < today:
            continue
        events += _convert(
            client, show, venue, _find_category(show, category_by_type), ticket_office
        )
    return [event for event in events if _last_day(event) >= today]


def _convert(
    client: PoliteClient,
    show: _ApiShow,
    venue: str,
    category: Category,
    ticket_office: TicketOffice | None,
) -> list[TimedEvent | PeriodEvent]:
    facts = {
        "venue": venue,
        "title": html.unescape(show.title.rendered),
        "category": category,
        "url": show.link,
    }
    if category in PERIOD_CATEGORIES:
        first_day = datetime.fromtimestamp(show.meta.start, PARIS).date()
        last_day = datetime.fromtimestamp(show.meta.end, PARIS).date()
        return [PeriodEvent.model_validate(facts | {"first_day": first_day, "last_day": last_day})]
    performances = _find_performances(client, show)
    seats = {}
    if ticket_office and show.meta.tickets:
        seats = ticket_office.read_seats(show.meta.tickets, performances)
    return [
        TimedEvent.model_validate(facts | {"starts_at": starts_at, "seats": seats.get(starts_at)})
        for starts_at in performances
    ]


def _last_day(event: TimedEvent | PeriodEvent) -> date:
    return event.last_day if isinstance(event, PeriodEvent) else event.starts_at.date()


def _read_shows(client: PoliteClient, website: str, place: int | str) -> Iterator[_ApiShow]:
    page_number = 1
    total_pages = 1
    while page_number <= total_pages:
        answer = client.get(
            website.rstrip("/") + API_PATH,
            {
                "per_page": 100,
                "page": page_number,
                "onct-event-lieu": place,
                "_fields": API_FIELDS,
            },
        )
        for show in answer.json():
            yield _ApiShow.model_validate(show)
        total_pages = int(answer.headers["X-WP-TotalPages"])
        page_number += 1


def _find_performances(client: PoliteClient, show: _ApiShow) -> list[datetime]:
    has_single_performance = show.meta.start + show.meta.duration == show.meta.end
    if has_single_performance:
        return [datetime.fromtimestamp(show.meta.start, PARIS)]
    return read_performances(client.get(show.link).text)


def _find_category(show: _ApiShow, category_by_type: Mapping[int, Category]) -> Category:
    for show_type, category in category_by_type.items():
        if show_type in show.types:
            return category
    return Category.OTHER


def read_performances(page: str) -> list[datetime]:
    """Read the start of each performance on the page of a show.

    The page has one block per month::

        <li data-month="janvier 2027">
          <div class="date">
            <p class="day">jeudi 28</p> <p class="hour">18:30 - 23:00</p>
          </div>
        </li>

    Raises:
        ValueError: If there is no date, which means that the page has changed.
    """
    performances = []
    for block in BeautifulSoup(page, "html.parser").select("[data-month]"):
        month_name, year = str(block["data-month"]).split()
        month = MONTHS.index(month_name) + 1
        for day, hour in zip(block.select(".day"), block.select(".hour"), strict=True):
            day_number = day.get_text().split()[-1]
            start = hour.get_text().split("-")[0].strip()
            performances.append(
                datetime.strptime(f"{year}-{month}-{day_number} {start}", "%Y-%m-%d %H:%M").replace(
                    tzinfo=PARIS
                )
            )
    if not performances:
        msg = "No performance found on the page of the show"
        raise ValueError(msg)
    return performances
