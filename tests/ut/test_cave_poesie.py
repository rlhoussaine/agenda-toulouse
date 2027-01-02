"""Unit tests for the Cave Poésie."""

from datetime import date, datetime

import pytest

from agenda_toulouse.collectors.cave_poesie import AGENDA, read_agenda
from agenda_toulouse.models import PARIS, Category, Seats

pytestmark = pytest.mark.unit

TODAY = date(2027, 1, 20)
LINK = "https://www.cave-poesie.com/exemple/"


def event(
    title: str, *, day: str = "mercredi 27 janvier 2027", hour: str = "21 h", link: str = LINK
) -> str:
    return f"""
    <div class="event all">
      <!--<h4>Wednesday 27 01</h4>--><h4>{day}</h4><h5>{hour}</h5>
      <h2><p><strong>{title}</strong></p></h2>
      <p class="btn-plus"><a href="{link}">+ d'infos</a></p>
      <p class="btn-resa"><a href="https://example.org/billets">réserver</a></p>
    </div>"""


def test_performance_is_read_without_its_genre_in_the_title() -> None:
    (performance,) = read_agenda(event("COMPLET – HYPER DURAS | Clak Compagnie| Théâtre"), TODAY)
    assert performance.title == "HYPER DURAS – Clak Compagnie"
    assert performance.category is Category.THEATRE
    assert performance.starts_at == datetime(2027, 1, 27, 21, 0, tzinfo=PARIS)
    assert str(performance.url) == LINK


@pytest.mark.parametrize(
    ("hour", "expected"),
    [
        ("18 h 30 ➜ 20 h 30", "18:30"),
        ("20 h | Sans réservation", "20:00"),
        ("10 h ➜ 13 h & 14 h ➜ 17 h", "10:00"),
    ],
)
def test_first_time_is_read(hour: str, expected: str) -> None:
    (performance,) = read_agenda(event("TRAB TOUR", hour=hour), TODAY)
    assert f"{performance.starts_at:%H:%M}" == expected


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("ATELIER DE LECTURE | Animé par une autrice", Category.WORKSHOP),
        ("NOTRE ATELIER de Fred Voss | Lecture musicale", Category.OTHER),
        ("[R.A.P.] | Concert & rencontre", Category.CONCERT),
        ("YOANNA | One woman show", Category.COMEDY),
    ],
    ids=["workshop", "word of the title", "two genres", "comedy"],
)
def test_category_comes_from_the_genre(title: str, expected: Category) -> None:
    assert read_agenda(event(title), TODAY)[0].category is expected


@pytest.mark.parametrize(
    ("button", "expected"),
    [
        ('<p class="btn-no-resa">complet</p>', Seats.SOLD_OUT),
        ('<p class="btn-no-resa">entrée libre</p>', None),
        ("", None),
    ],
    ids=["sold out", "free entry", "on sale"],
)
def test_seats(button: str, expected: Seats | None) -> None:
    page = event("TRAB TOUR").replace("</div>", f"{button}</div>")
    assert read_agenda(page, TODAY)[0].seats is expected


def test_past_performances_are_skipped() -> None:
    assert read_agenda(event("TRAB TOUR", day="mardi 19 janvier 2027"), TODAY) == []


def test_missing_link_gives_the_agenda() -> None:
    assert str(read_agenda(event("TRAB TOUR", link=""), TODAY)[0].url) == AGENDA


@pytest.mark.parametrize(
    "page", ["<h1>Nouvelle présentation</h1>", event("TRAB TOUR", hour="en soirée")]
)
def test_changed_page_is_an_error(page: str) -> None:
    with pytest.raises(ValueError, match="found"):
        read_agenda(page, TODAY)
