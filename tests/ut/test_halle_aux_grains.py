"""Unit tests for the Halle aux Grains."""

from datetime import date, datetime, timedelta

import httpx
import pytest

from agenda_toulouse.collectors.halle_aux_grains import PROGRAMME, collect, read_programme
from agenda_toulouse.french import format_day
from agenda_toulouse.models import PARIS, Category
from agenda_toulouse.web import PoliteClient

pytestmark = pytest.mark.unit

TODAY = date(2027, 1, 2)


def block(organiser: str, title: str, when: str) -> str:
    return f"""
    <div class="wp-block-column">
      <p class="has-gold-color"><strong>{organiser}</strong></p>
      <p>{title}</p>
      <div class="wp-block-spacer"></div>
      <p>{when}</p>
      <a href="https://example.org/billets">réserver</a>
    </div>"""


def read_starts(when: str) -> list[str]:
    events = read_programme(block("Grands interprètes", "Récital", when), TODAY)
    return [f"{event.starts_at:%d/%m/%Y %H:%M}" for event in events]


def test_concert_is_read_with_the_page_of_the_hall_as_link() -> None:
    page = block("Grands interprètes", "<strong>Avishai Cohen</strong>", "Lundi 15 février • 20h")
    (event,) = read_programme(page, TODAY)
    assert event.title == "Avishai Cohen"
    assert event.category is Category.CONCERT
    assert event.starts_at == datetime(2027, 2, 15, 20, 0, tzinfo=PARIS)
    assert str(event.url) == PROGRAMME


@pytest.mark.parametrize(
    ("when", "expected"),
    [
        ("Mardi 26 janvier • 12h30", ["26/01/2027 12:30"]),
        ("Dimanche 7 mars • 11h et 16h", ["07/03/2027 11:00", "07/03/2027 16:00"]),
        (
            "Jeudi 6, Vendredi 7 et samedi 8 mai • 20h",
            ["06/05/2027 20:00", "07/05/2027 20:00", "08/05/2027 20:00"],
        ),
        ("Mardi 8 décembre • 20h", []),
    ],
    ids=["one", "two times", "three days", "past"],
)
def test_every_performance_to_come_is_read(when: str, expected: list[str]) -> None:
    assert read_starts(when) == expected


def test_category_of_other_organisers_is_not_guessed() -> None:
    page = block("Une production", "Un humoriste", "Mercredi 10 février • 20h")
    assert read_programme(page, TODAY)[0].category is Category.OTHER


def test_concerts_of_the_orchestra_are_left_to_the_api() -> None:
    page = block("Orchestre national du Capitole", "Gala", "Du 31 décembre au 2 janvier")
    assert read_programme(page, TODAY) == []


def test_changed_page_is_an_error() -> None:
    with pytest.raises(ValueError, match="No concert"):
        read_programme("<h1>Nouvelle présentation du site</h1>", TODAY)


def test_both_sources_are_collected() -> None:
    tomorrow = datetime.now(PARIS).date() + timedelta(days=1)
    when = f"{format_day(tomorrow).removesuffix(str(tomorrow.year))} • 20h"
    start = int(datetime(2099, 5, 1, 20, 0, tzinfo=PARIS).timestamp())
    concert = {
        "link": "https://onct.toulouse.fr/gala/",
        "title": {"rendered": "Gala"},
        "meta": {
            "onct-event-timestamp": start,
            "onct-event-end-timestamp": start + 3600,
            "onct-event-duration": 3600,
        },
        "onct-event-type": [26],
    }

    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        if request.url.path.startswith("/wp-json/"):
            return httpx.Response(200, json=[concert], headers={"X-WP-TotalPages": "1"})
        return httpx.Response(200, text=block("OSET", "Symphonie", when))

    with PoliteClient(delay=0, transport=httpx.MockTransport(answer)) as client:
        events = collect(client)
    assert [event.title for event in events] == ["Gala", "Symphonie"]
