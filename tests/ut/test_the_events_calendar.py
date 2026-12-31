"""Unit tests for the reader of "The Events Calendar" websites."""

from datetime import date

import httpx
import pytest

from agenda_toulouse.models import Category, Event, PeriodEvent, TimedEvent
from agenda_toulouse.readers.the_events_calendar import read_events
from agenda_toulouse.web import PoliteClient

pytestmark = pytest.mark.unit


def api_event(start: str, end: str, *, title: str = "Le Cid", **changes: object) -> dict:
    """Return an event in the format of the API, with one field we ignore."""
    return {
        "title": title,
        "url": "https://example.org/le-cid",
        "all_day": False,
        "start_date": start,
        "end_date": end,
        "description": "<p>Ignoré</p>",
    } | changes


def read(*pages: list[dict], category_by_genre: dict[str, Category] | None = None) -> list[Event]:
    """Read a fake website whose API returns these pages."""

    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        page = pages[int(request.url.params["page"]) - 1]
        return httpx.Response(200, json={"events": page, "total_pages": len(pages)})

    with PoliteClient(delay=0, transport=httpx.MockTransport(answer)) as client:
        return read_events(
            client,
            "https://example.org/",
            venue="salle-exemple",
            category=Category.THEATRE,
            category_by_genre=category_by_genre,
        )


def starts(events: list[Event]) -> list[str]:
    return [f"{e.starts_at:%d/%m %H:%M}" for e in events if isinstance(e, TimedEvent)]


def test_every_page_is_read() -> None:
    events = read(
        [api_event("2027-01-07 20:00:00", "2027-01-07 21:30:00")],
        [api_event("2027-01-08 20:00:00", "2027-01-08 21:30:00")],
    )
    assert starts(events) == ["07/01 20:00", "08/01 20:00"]


def test_empty_agenda_gives_no_event() -> None:
    assert read([]) == []


def test_title_is_cleaned() -> None:
    title = "J&#8217;attends  peu &#038; j&rsquo;aspire"
    events = read([api_event("2027-01-07 20:00:00", "2027-01-07 21:30:00", title=title)])
    assert events[0].title == "J’attends peu & j’aspire"  # noqa: RUF001


def test_two_day_event_is_two_performances() -> None:
    events = read([api_event("2027-02-04 20:30:00", "2027-02-05 21:30:00")])
    assert starts(events) == ["04/02 20:30", "05/02 20:30"]


def test_performance_ending_after_midnight_is_a_single_one() -> None:
    events = read([api_event("2027-02-04 22:00:00", "2027-02-05 01:00:00")])
    assert starts(events) == ["04/02 22:00"]


@pytest.mark.parametrize(
    ("changes", "last_day"),
    [
        ({"end": "2027-02-10 21:30:00"}, date(2027, 2, 10)),
        ({"end": "2027-02-04 23:59:59", "all_day": True}, date(2027, 2, 4)),
    ],
    ids=["more than two days", "time unknown"],
)
def test_other_events_are_kept_as_a_period(changes: dict, last_day: date) -> None:
    (event,) = read([api_event("2027-02-04 20:30:00", **changes)])
    assert isinstance(event, PeriodEvent)
    assert (event.first_day, event.last_day) == (date(2027, 2, 4), last_day)


def test_performance_announced_twice_is_kept_once_with_its_own_link() -> None:
    own_link = "https://example.org/le-cid/2027-04-23"
    events = read(
        [
            api_event("2027-04-22 20:00:00", "2027-04-23 21:30:00"),
            api_event("2027-04-23 20:00:00", "2027-04-23 21:30:00", url=own_link),
        ]
    )
    assert starts(events) == ["22/04 20:00", "23/04 20:00"]
    assert str(events[1].url) == own_link


def test_unexpected_format_is_an_error() -> None:
    with pytest.raises(ValueError, match="start_date"):
        read([{"title": "Le Cid"}])


@pytest.mark.parametrize(
    ("custom_fields", "expected"),
    [
        ([], Category.THEATRE),
        ({"f3": {"label": "Genre", "value": "Farce"}}, Category.THEATRE),
        ({"f3": {"label": "Genre", "value": "Festival de chant"}}, Category.CONCERT),
        ({"f2": {"label": "Auteur", "value": "Un auteur de chant"}}, Category.THEATRE),
    ],
    ids=["no field", "other genre", "known genre", "other field"],
)
def test_genre_can_change_the_category(custom_fields: object, expected: Category) -> None:
    events = read(
        [api_event("2027-01-07 20:00:00", "2027-01-07 21:30:00", custom_fields=custom_fields)],
        category_by_genre={"chant": Category.CONCERT},
    )
    assert events[0].category is expected


def test_website_category_can_change_the_category() -> None:
    events = read(
        [api_event("2027-01-20 18:30:00", "2027-01-20 19:30:00", categories=[{"name": "Visite"}])],
        category_by_genre={"Visite": Category.VISIT},
    )
    assert events[0].category is Category.VISIT
