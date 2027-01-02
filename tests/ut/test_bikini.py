"""Unit tests for the programme of the Bikini."""

import json
from typing import Any

import pytest

from agenda_toulouse.collectors.bikini import read_programme
from agenda_toulouse.models import Category, Seats

pytestmark = pytest.mark.unit


def make_page(**changes: Any) -> str:
    event = {
        "title": "JERSEY",
        "slug": {"current": "jersey"},
        "status": "",
        "date": "2027-01-09T18:30:00.000Z",
        "style": "Electro",
        "eventTypes": [{"name": "Concert"}],
        "place": {"name": "Le Bikini", "bikini": True},
    }
    data = f'5:{{"month":"2027-01","events":{json.dumps([event | changes])}}}'
    # The data is cut anywhere, even in the middle of a word.
    pieces = [[0], [1, data[:60]], [2, None], [1, data[60:]]]
    scripts = [f"<script>self.__next_f.push({json.dumps(piece)})</script>" for piece in pieces]
    return "<script>let x = 1</script>" + "".join(scripts)


def test_a_concert() -> None:
    [event] = read_programme(make_page())
    assert event.title == "JERSEY"
    assert event.category == Category.CONCERT
    assert event.starts_at.isoformat() == "2027-01-09T19:30:00+01:00"
    assert str(event.url) == "https://lebikini.com/2027/01/09/jersey"


def test_the_address_of_the_page_uses_the_local_day() -> None:
    [event] = read_programme(make_page(date="2027-01-09T23:30:00.000Z"))
    assert str(event.url) == "https://lebikini.com/2027/01/10/jersey"


@pytest.mark.parametrize(
    ("types", "expected"),
    [([{"name": "Humour"}], Category.COMEDY), ([{"name": "Convention"}], Category.OTHER)],
)
def test_category(types: list[dict[str, str]], expected: Category) -> None:
    [event] = read_programme(make_page(eventTypes=types))
    assert event.category == expected


@pytest.mark.parametrize(
    "changes",
    [
        {"place": {"name": "Le Rex", "bikini": False}},
        {"place": None},
        {"status": "postponed"},
        {"style": "Navette - Aller/Retour"},
    ],
    ids=["another hall", "unknown place", "postponed", "shuttle bus"],
)
def test_left_out(changes: dict[str, Any]) -> None:
    assert read_programme(make_page(**changes)) == []


@pytest.mark.parametrize(
    ("status", "expected"),
    [("", None), ("full", Seats.SOLD_OUT), ("almost", Seats.FEW_LEFT)],
)
def test_seats(status: str, expected: Seats | None) -> None:
    [event] = read_programme(make_page(status=status))
    assert event.seats is expected


def test_a_changed_page_is_a_failure() -> None:
    with pytest.raises(ValueError, match="No list of events"):
        read_programme("<p>Bonjour</p>")
