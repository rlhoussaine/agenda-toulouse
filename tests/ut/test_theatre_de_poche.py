"""Unit tests for the Théâtre de Poche."""

from datetime import date, datetime, timedelta

import httpx
import pytest

from agenda_toulouse.collectors.theatre_de_poche import PROGRAMME, collect, read_month
from agenda_toulouse.french import format_date
from agenda_toulouse.models import PARIS, TimedEvent
from agenda_toulouse.web import PoliteClient

pytestmark = pytest.mark.unit

SHOW = f"{PROGRAMME}fevrier/la-force-du-coquelicot/"


def column(days: str, hour: str = "20h30", link: str = SHOW) -> str:
    return f"""
    <div class="wp-block-column"><div><h3>{days}</h3><p>{hour}</p></div>
      <a href="{link}"><img src="affiche.jpg"></a>
    </div>"""


@pytest.mark.parametrize(
    ("days", "today", "expected"),
    [
        ("19 &amp; 20 février", date(2027, 1, 1), [date(2027, 2, 19), date(2027, 2, 20)]),
        ("08 janvier", date(2026, 12, 20), [date(2027, 1, 8)]),
        ("18 décembre", date(2027, 1, 1), [date(2026, 12, 18)]),
    ],
    ids=["two days", "next year", "last year"],
)
def test_year_is_the_closest_one(days: str, today: date, expected: list[date]) -> None:
    performances = read_month(column(days), today)
    assert [starts_at.date() for _, starts_at in performances] == expected


def test_empty_columns_and_dates_without_link_are_skipped() -> None:
    page = column("", "") + column("12 février", link="https://example.org/affiche.jpg")
    assert read_month(page, date(2027, 1, 1)) == []


def collect_from(programme: str) -> list[tuple[str, datetime]]:
    tomorrow = datetime.now(PARIS).date() + timedelta(days=1)
    yesterday = tomorrow - timedelta(days=2)
    month = "".join(
        column(format_date(day).rsplit(" ", 1)[0], "11h") for day in (yesterday, tomorrow)
    )
    pages = {
        "/la-programmation-2/": programme,
        "/la-programmation-2/fevrier/": month,
        httpx.URL(SHOW).path: "<head><title>La force du coquelicot – Accueil</title></head>",
    }

    def answer(request: httpx.Request) -> httpx.Response:
        text = pages.get(request.url.path)
        return httpx.Response(404) if text is None else httpx.Response(200, text=text)

    with PoliteClient(delay=0, transport=httpx.MockTransport(answer)) as client:
        return [
            (event.title, event.starts_at)
            for event in collect(client)
            if isinstance(event, TimedEvent)
        ]


def test_title_is_read_on_the_page_of_the_show() -> None:
    ((title, starts_at),) = collect_from(f'<a href="{PROGRAMME}fevrier/">Février</a>')
    assert title == "La force du coquelicot"
    assert starts_at.hour == 11
    assert starts_at > datetime.now(PARIS)


def test_programme_without_month_is_an_error() -> None:
    with pytest.raises(ValueError, match="No month"):
        collect_from("<h1>Nouvelle présentation</h1>")
