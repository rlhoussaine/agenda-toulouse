"""Reader for websites using the WordPress plugin "The Events Calendar".

The plugin publishes the agenda as JSON, without a key, at
``/wp-json/tribe/events/v1/events``. By default it returns the events from
today onwards.

Most venues only need ``read_events``. The others, which choose or correct their
events, read them with ``read_api_events`` and convert them with ``convert``.
"""

import html
from collections.abc import Iterator, Mapping
from datetime import date, datetime, timedelta

from pydantic import BaseModel

from agenda_toulouse.models import PARIS, Category, Event, PeriodEvent, TimedEvent
from agenda_toulouse.web import PoliteClient

API_PATH = "/wp-json/tribe/events/v1/events"
PAGE_SIZE = 50


class _CustomField(BaseModel):
    label: str
    value: str


class _ApiCategory(BaseModel):
    name: str


class _ApiVenue(BaseModel):
    venue: str


class ApiEvent(BaseModel):
    """The fields we need from the API. The other ones are ignored."""

    title: str
    url: str
    all_day: bool
    # Local time in Toulouse, without time zone: "2027-01-07 20:00:00".
    start_date: datetime
    end_date: datetime
    description: str = ""
    categories: list[_ApiCategory] = []
    # The API returns an empty list, instead of a dictionary, when there is none.
    venue: _ApiVenue | list[_ApiVenue] = []
    custom_fields: dict[str, _CustomField] | list[_CustomField] = {}


class _ApiPage(BaseModel):
    events: list[ApiEvent]
    total_pages: int


def read_events(
    client: PoliteClient,
    website: str,
    *,
    venue: str,
    category: Category,
    category_by_genre: Mapping[str, Category] | None = None,
) -> list[Event]:
    """Read all upcoming events of a website.

    Args:
        client: HTTP client.
        website: Root of the website, such as ``https://example.org``.
        venue: Slug of the venue.
        category: Category given to the events by default.
        category_by_genre: Other categories, for events whose category or
            "Genre" field on the website contains the given text.

    Returns:
        The events, without duplicates.
    """
    events: dict[tuple[str, object], Event] = {}
    for api_event in read_api_events(client, website):
        event_category = _find_category(api_event, category_by_genre or {}, category)
        for event in convert(api_event, venue, event_category):
            # The same performance can be announced twice: keep the last one.
            start = event.starts_at if isinstance(event, TimedEvent) else event.first_day
            events[event.title, start] = event
    return list(events.values())


def read_api_events(client: PoliteClient, website: str) -> Iterator[ApiEvent]:
    """Read all upcoming events of a website, as the API gives them."""
    page_number = 1
    total_pages = 1
    while page_number <= total_pages:
        answer = client.get(
            website.rstrip("/") + API_PATH, {"per_page": PAGE_SIZE, "page": page_number}
        )
        page = _ApiPage.model_validate(answer.json())
        yield from page.events
        total_pages = page.total_pages
        page_number += 1


def _find_category(
    api_event: ApiEvent, category_by_genre: Mapping[str, Category], default: Category
) -> Category:
    """Return the category matching the genre, or the default one.

    Depending on the venue, the genre is in the categories or in a custom field.
    """
    fields = api_event.custom_fields
    values = fields.values() if isinstance(fields, dict) else fields
    genres = [field.value for field in values if field.label == "Genre"]
    genres += [api_category.name for api_category in api_event.categories]
    for text, category in category_by_genre.items():
        if any(text in genre for genre in genres):
            return category
    return default


def convert(api_event: ApiEvent, venue: str, category: Category) -> list[TimedEvent | PeriodEvent]:
    """Convert an API event, which can cover several performances."""
    title = " ".join(html.unescape(api_event.title).split())
    start = api_event.start_date
    first_day = start.date()
    last_day = _last_day(api_event)

    # Some venues enter "Thursday and Friday at 20:30" as one event ending on
    # Friday. With two days, both are performances. With more, there may be days
    # off in between: we do not invent performances and keep the period.
    if api_event.all_day or last_day - first_day > timedelta(days=1):
        return [
            PeriodEvent.model_validate(
                {
                    "venue": venue,
                    "title": title,
                    "category": category,
                    "url": api_event.url,
                    "first_day": first_day,
                    "last_day": last_day,
                }
            )
        ]
    return [
        TimedEvent.model_validate(
            {
                "venue": venue,
                "title": title,
                "category": category,
                "url": api_event.url,
                "starts_at": datetime.combine(day, start.time(), tzinfo=PARIS),
            }
        )
        for day in sorted({first_day, last_day})
    ]


def _last_day(api_event: ApiEvent) -> date:
    """Return the day of the last performance.

    A show from 22:00 to 01:00 ends the day after, but is a single performance.
    """
    start, end = api_event.start_date, api_event.end_date
    ends_after_midnight = end.date() > start.date() and end.time() <= start.time()
    return end.date() - timedelta(days=1) if ends_after_midnight else end.date()
