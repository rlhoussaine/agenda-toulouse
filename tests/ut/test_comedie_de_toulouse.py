"""Unit tests for the programme of the Comédie de Toulouse."""

import pytest

from agenda_toulouse.collectors.comedie_de_toulouse import read_programme
from agenda_toulouse.models import Seats

pytestmark = pytest.mark.unit


def make_page(title: str = "LES PARTICULES") -> str:
    return f"""
    <article class="progCard reveal">
      <ul>
        <li data-from="2027-01-07" data-label="Jeu. 7 janv., 20h30">Réserver</li>
        <li data-from="2027-04-08" data-label="Jeu. 8 avr., 21h15" data-st="Complet">Complet</li>
      </ul>
      <h3 class="progName"><a href="https://www.lacomediedetoulouse.com/fr/celia/">CELIA</a></h3>
      <p class="progTitle">{title}</p>
    </article>"""


def test_each_date_is_a_performance() -> None:
    events = read_programme(make_page())
    assert [event.starts_at.isoformat() for event in events] == [
        "2027-01-07T20:30:00+01:00",
        "2027-04-08T21:15:00+02:00",
    ]


@pytest.mark.parametrize(
    ("title", "expected"),
    [("LES PARTICULES", "CELIA : LES PARTICULES"), ("", "CELIA"), ("!! COMPLET !!", "CELIA")],
)
def test_title(title: str, expected: str) -> None:
    assert {event.title for event in read_programme(make_page(title))} == {expected}


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("LES PARTICULES", [None, Seats.SOLD_OUT]),
        ("!! COMPLET !!", [Seats.SOLD_OUT, Seats.SOLD_OUT]),
    ],
    ids=["one date", "whole show"],
)
def test_seats(title: str, expected: list[Seats | None]) -> None:
    assert [event.seats for event in read_programme(make_page(title))] == expected


def test_a_changed_page_is_a_failure() -> None:
    with pytest.raises(ValueError, match="No show"):
        read_programme("<p>Bonjour</p>")
