"""Unit tests for the reader of the city websites, through the Théâtre du Capitole."""

from datetime import date, datetime

import httpx
import pytest

from agenda_toulouse.collectors.capitole import CAPITOLE_PLACE, collect
from agenda_toulouse.models import PARIS, Category, Event, PeriodEvent, TimedEvent
from agenda_toulouse.readers.toulouse_city import read_events, read_performances
from agenda_toulouse.web import PoliteClient

pytestmark = pytest.mark.unit

# Far in the future, because the collector ignores past performances.
PAGE = """
<li data-month="décembre 2099">
  <div class="date"><p class="day">jeudi 31</p><p class="hour">18:30 - 23:00</p></div>
</li>
<li data-month="janvier 2100">
  <div class="date"><p class="day">dimanche 3</p><p class="hour">15:00 - 19:30</p></div>
</li>
"""
PAST_MONTH = """
<li data-month="mai 2020">
  <div class="date"><p class="day">samedi 9</p><p class="hour">20:00 - 22:00</p></div>
</li>
"""


def show(
    slug: str,
    *,
    show_type: int = 5,
    start: datetime = datetime(2099, 12, 31, 18, 30, tzinfo=PARIS),
    end: datetime = datetime(2100, 1, 3, 19, 30, tzinfo=PARIS),
) -> dict:
    """Return a show in the format of the API. Its first performance lasts an hour."""
    return {
        "link": f"https://opera.toulouse.fr/{slug}/",
        "title": {"rendered": "L&rsquo;Opéra"},
        "meta": {
            "onct-event-timestamp": int(start.timestamp()),
            "onct-event-end-timestamp": int(end.timestamp()),
            "onct-event-duration": 3600,
        },
        "onct-event-type": [show_type],
    }


def collect_from(*api_pages: list[dict], page: str = PAGE) -> list[TimedEvent]:
    """Collect a fake website where all shows have the same page."""

    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        if request.url.path.startswith("/wp-json/"):
            # Only the events of the venue are asked for.
            assert request.url.params["onct-event-lieu"] == str(CAPITOLE_PLACE)
            return httpx.Response(
                200,
                json=api_pages[int(request.url.params["page"]) - 1],
                headers={"X-WP-TotalPages": str(len(api_pages))},
            )
        return httpx.Response(200, text=page)

    with PoliteClient(delay=0, transport=httpx.MockTransport(answer)) as client:
        return [event for event in collect(client) if isinstance(event, TimedEvent)]


def test_performances_are_read_across_months() -> None:
    assert read_performances(PAGE) == [
        datetime(2099, 12, 31, 18, 30, tzinfo=PARIS),
        datetime(2100, 1, 3, 15, 0, tzinfo=PARIS),
    ]


def test_page_without_date_is_an_error() -> None:
    with pytest.raises(ValueError, match="No performance"):
        read_performances("<h1>Nouvelle présentation du site</h1>")


def test_each_performance_is_an_event() -> None:
    events = collect_from([show("lohengrin")])
    assert [event.starts_at.day for event in events] == [31, 3]
    assert events[0].title == "L’Opéra"  # noqa: RUF001
    assert str(events[0].url) == "https://opera.toulouse.fr/lohengrin/"


def test_every_api_page_is_read() -> None:
    assert len(collect_from([show("a")], [show("b")])) == 4


@pytest.mark.parametrize(
    ("show_type", "expected"),
    [(5, Category.OPERA), (7, Category.CONCERT), (23, Category.DANCE), (999, Category.OTHER)],
    ids=["opera", "recital", "ballet", "unknown"],
)
def test_category_comes_from_the_type(show_type: int, expected: Category) -> None:
    assert collect_from([show("a", show_type=show_type)])[0].category is expected


def test_single_performance_is_read_without_opening_the_page() -> None:
    start = datetime(2099, 5, 1, 20, 0, tzinfo=PARIS)
    end = datetime(2099, 5, 1, 21, 0, tzinfo=PARIS)
    events = collect_from([show("a", start=start, end=end)], page="page illisible")
    assert [event.starts_at for event in events] == [start]


def test_past_shows_are_skipped() -> None:
    past = show(
        "a",
        start=datetime(2020, 5, 9, 20, 0, tzinfo=PARIS),
        end=datetime(2020, 5, 10, 22, 0, tzinfo=PARIS),
    )
    assert collect_from([past]) == []


def test_past_performances_of_a_running_show_are_skipped() -> None:
    assert len(collect_from([show("a")], page=PAST_MONTH + PAGE)) == 2


def test_visit_of_an_exhibition_is_a_visit() -> None:
    both_types = show("a", show_type=1) | {"onct-event-type": [1, 2]}

    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        if request.url.path.startswith("/wp-json/"):
            assert request.url.params["onct-event-lieu"] == "3,4"
            return httpx.Response(200, json=[both_types], headers={"X-WP-TotalPages": "1"})
        return httpx.Response(200, text=PAGE)

    with PoliteClient(delay=0, transport=httpx.MockTransport(answer)) as client:
        events = read_events(
            client,
            "https://example.org",
            venue="musee-exemple",
            place="3,4",
            category_by_type={2: Category.VISIT, 1: Category.EXHIBITION},
        )
    assert [event.category for event in events] == [Category.VISIT, Category.VISIT]


def test_exhibition_is_a_single_event() -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        headers = {"X-WP-TotalPages": "1"}
        return httpx.Response(200, json=[show("expo", show_type=1)], headers=headers)

    with PoliteClient(delay=0, transport=httpx.MockTransport(answer)) as client:
        events: list[Event] = read_events(
            client,
            "https://example.org",
            venue="musee-exemple",
            place=CAPITOLE_PLACE,
            category_by_type={1: Category.EXHIBITION},
        )
    (event,) = events
    assert isinstance(event, PeriodEvent)
    assert (event.first_day, event.last_day) == (date(2099, 12, 31), date(2100, 1, 3))
