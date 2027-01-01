"""Unit tests for the agenda of the city hall."""

from datetime import date

import httpx
import pytest

from agenda_toulouse.models import Category, Event, PeriodEvent, TimedEvent
from agenda_toulouse.readers.city_agenda import read_event, read_events
from agenda_toulouse.web import PoliteClient

pytestmark = pytest.mark.unit

URL = "https://metropole.toulouse.fr/agenda/le-petit-lac"
TODAY = date(2027, 1, 2)
JANUARY = {"Janvier 2027": ["Samedi 30 11:00"]}


def make_page(
    months: dict[str, list[str]],
    *,
    title: str = "Le petit Lac",
    event_type: str = "Culture - Spectacle - Musique",
    introduction: str = "",
) -> str:
    """Write the page of an event. Each time is such as "Samedi 30 11:00"."""
    heads = "".join(f'<td><span class="active-date">{month}</span></td>' for month in months)
    cells = ""
    for times in months.values():
        # The website makes one list per week.
        weeks = ""
        for text in times:
            day, _, hour = text.rpartition(" ")
            line = f'<span class="date">{day}</span><span class="time">{hour} - 23:59</span>'
            weeks += f"<ul><li>{line}</li></ul>"
        cells += f"<td>{weeks}</td>"
    return f"""
    <h1 class="info__container-title">{title}</h1>
    <p class="info__container-cat">{event_type}</p>
    <div class="calendar-sidebar"><table>
      <tr>{heads}</tr><tr><td><button></button></td></tr><tr>{cells}</tr>
    </table></div>
    <div class="field--name-field-chapeau"><p>{introduction}</p></div>"""


def read(page: str) -> list[Event]:
    return read_event(page, venue="renan", url=URL, today=TODAY)


def read_starts(page: str) -> list[str]:
    return [
        f"{event.starts_at:%d/%m/%Y %H:%M}" for event in read(page) if isinstance(event, TimedEvent)
    ]


def test_each_upcoming_performance_is_an_event() -> None:
    page = make_page(
        {
            "Décembre 2026": ["Mardi 1 12:30"],
            "Janvier 2027": ["Mardi 12 12:30", "Samedi 30 11:00"],
            "Février 2027": ["Mardi 23 12:30"],
        }
    )
    assert read_starts(page) == ["12/01/2027 12:30", "30/01/2027 11:00", "23/02/2027 12:30"]


def test_exhibition_is_one_period() -> None:
    page = make_page(
        {"Décembre 2026": ["Jeudi 10 09:00"], "Janvier 2027": ["Lundi 4 09:00", "Mardi 5 09:00"]},
        event_type="Culture - Exposition",
    )
    [event] = read(page)
    assert isinstance(event, PeriodEvent)
    assert (event.first_day, event.last_day) == (date(2026, 12, 10), date(2027, 1, 5))


def test_opening_of_an_exhibition_keeps_its_time() -> None:
    page = make_page(JANUARY, event_type="Culture - Exposition")
    assert read_starts(page) == ["30/01/2027 11:00"]


def test_many_times_are_opening_hours() -> None:
    days = [f"Jour {day} {hour}:00" for day in range(3, 32) for hour in (10, 14, 16)]
    [event] = read(make_page({"Janvier 2027": days}, event_type="Culture - Visite"))
    assert isinstance(event, PeriodEvent)


@pytest.mark.parametrize(
    ("event_type", "introduction", "expected"),
    [
        ("Culture - Spectacle - Musique", "Danse / Théâtre", Category.DANCE),
        ("Culture - Spectacle - Musique", "Jeune public / Cirque", Category.THEATRE),
        ("Culture - Spectacle - Musique", "concert", Category.CONCERT),
        ("Culture - Spectacle - Musique", "Dès 3 ans", Category.THEATRE),
        ("Culture - Fête - Festival", "Théâtre / Cie du Matin", Category.THEATRE),
        ("Patrimoine - Stage - Atelier", "Danse", Category.WORKSHOP),
        ("Culture - Tous", "", Category.OTHER),
    ],
)
def test_category(event_type: str, introduction: str, expected: Category) -> None:
    [event] = read(make_page(JANUARY, event_type=event_type, introduction=introduction))
    assert event.category is expected


def test_cancelled_event_is_not_read() -> None:
    assert read(make_page(JANUARY, title="FRENCH 79 [Annulé]")) == []


def test_page_without_date_is_a_failure() -> None:
    with pytest.raises(ValueError, match="No date"):
        read(make_page({}))


def card(link: str, place: str, theme: str = "Culture") -> str:
    return f"""
    <article class="list__card"><h3><a href="/agenda/{link}">Titre</a></h3>
      <p class="list__category">{theme}</p><span class="list__lieux">{place}</span>
    </article>"""


def search(pages: list[str]) -> tuple[list[Event], list[str]]:
    """Search the events of Renan, and give the pages which were read."""
    paths: list[str] = []

    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        if request.url.path == "/agenda":
            return httpx.Response(200, text=pages[int(request.url.params["page"])])
        paths.append(request.url.path)
        return httpx.Response(200, text=make_page({"Janvier 2100": ["Samedi 30 11:00"]}))

    with PoliteClient(delay=0, transport=httpx.MockTransport(answer)) as client:
        events = read_events(client, venue="renan", search="renan", places={"Renan"})
    return events, paths


def test_only_cultural_events_of_the_place_are_read() -> None:
    form = '<select name="items_per_page"></select>'
    first_page = form + card("lac", "Renan") + card("maire", "Renan", "Participation citoyenne")
    first_page += card("ailleurs", "Bonnefoy") * 46
    events, paths = search([first_page, form + card("bal", "Renan") + card("lac", "Renan")])
    assert paths == ["/agenda/lac", "/agenda/bal"]
    assert [event.venue for event in events] == ["renan", "renan"]


def test_changed_search_is_a_failure() -> None:
    with pytest.raises(ValueError, match="has changed"):
        search(["<p>Maintenance</p>"])
