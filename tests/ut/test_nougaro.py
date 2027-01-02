"""Unit tests for the programme of the Salle Nougaro."""

import pytest

from agenda_toulouse.collectors.nougaro import read_programme
from agenda_toulouse.models import Category, Seats

pytestmark = pytest.mark.unit


def make_block(*genres: str, state: str = "annule complet", when: str = "20h30") -> str:
    items = "".join(f"<li><span>{genre}</span></li>" for genre in genres)
    return f"""
    <div class="next_events_item {state}">
      <div class="image"><a href="https://sallenougaro.com/spectacle/le-souper/"></a></div>
      <div class="infos">
        <div class="categ"><ul>{items}</ul></div>
        <div class="date_in_single">jeudi 21 janvier 2027 • {when}</div>
        <h3><a href="https://sallenougaro.com/spectacle/le-souper/">L&#039;autre souper</a></h3>
      </div>
      <div class="tarifs"><div class="date_in_single">COMPLET</div></div>
    </div>"""


def make_page(*blocks: str) -> str:
    return f'<div class="next_events_holder">{"".join(blocks)}</div>'


def test_a_performance_is_read() -> None:
    [event] = read_programme(make_page(make_block("Théâtre")))
    assert event.title == "L'autre souper"
    assert event.starts_at.isoformat() == "2027-01-21T20:30:00+01:00"
    assert str(event.url) == "https://sallenougaro.com/spectacle/le-souper/"


def test_sold_out_is_kept_but_cancelled_is_not() -> None:
    page = make_page(
        make_block(state="annule complet1", when="19h00"), make_block(state="annule1 complet")
    )
    assert [event.starts_at.hour for event in read_programme(page)] == [19]


@pytest.mark.parametrize(
    ("state", "expected"),
    [
        ("annule complet dernieresplaces", None),
        ("annule complet1 dernieresplaces", Seats.SOLD_OUT),
        ("annule complet dernieresplaces1", Seats.FEW_LEFT),
    ],
)
def test_seats(state: str, expected: Seats | None) -> None:
    [event] = read_programme(make_page(make_block(state=state)))
    assert event.seats is expected


@pytest.mark.parametrize(
    ("genres", "category"),
    [
        (["Jazz"], Category.CONCERT),
        (["Soul", "Musique du Monde"], Category.CONCERT),
        (["Jeune public", "Théâtre"], Category.THEATRE),
        (["Jeune public"], Category.OTHER),
        ([], Category.CONCERT),
    ],
)
def test_category(genres: list[str], category: Category) -> None:
    [event] = read_programme(make_page(make_block(*genres)))
    assert event.category == category


def test_an_empty_programme_is_not_a_failure() -> None:
    assert read_programme(make_page()) == []


@pytest.mark.parametrize(
    "page", ["<p>Bonjour</p>", make_page(make_block(when="bientôt"))], ids=["no list", "no time"]
)
def test_a_changed_page_is_a_failure(page: str) -> None:
    with pytest.raises(ValueError):  # noqa: PT011
        read_programme(page)
