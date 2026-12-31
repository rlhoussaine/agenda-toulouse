"""Unit tests for the season of the Théâtre du Pont Neuf."""

import pytest

from agenda_toulouse.collectors.pont_neuf import find_season, read_season
from agenda_toulouse.models import Category

pytestmark = pytest.mark.unit

URL = "https://www.theatredupontneuf.fr/spectacles26-27/"


def make_page(days: str, title: str = "La Chute") -> str:
    return f"<h1>SPECTACLES Saison 26-27</h1><h2>{title}</h2><h3>{days}</h3>"


@pytest.mark.parametrize(
    ("days", "expected"),
    [
        ("jeudi 28 et vendredi 29 janvier | 20h30", ["2027-01-28 20:30", "2027-01-29 20:30"]),
        ("Du vendredi 18 au samedi 19 décembre | 20h", ["2026-12-18 20:00", "2026-12-19 20:00"]),
    ],
)
def test_the_year_comes_from_the_season(days: str, expected: list[str]) -> None:
    events = read_season(make_page(days), URL)
    assert [f"{event.starts_at:%Y-%m-%d %H:%M}" for event in events] == expected
    assert {event.title for event in events} == {"La Chute"}


@pytest.mark.parametrize(
    "heading",
    [
        "semaine du 23 mars",
        "Représentation à l'Espace Roguet vendredi 21 mai à 20h30",
        "Une programmation du Théâtre Sorano",
    ],
)
def test_other_headings_are_ignored(heading: str) -> None:
    page = make_page(heading) + "<h2>Girls and Boys</h2><h3>jeudi 29 avril | 20h30</h3>"
    [event] = read_season(page, URL)
    assert event.title == "Girls and Boys"


def test_a_jazz_evening_is_a_concert() -> None:
    [event] = read_season(make_page("jeudi 15 avril | 20h30", "Un Pavé dans le Jazz"), URL)
    assert event.category == Category.CONCERT


def test_the_page_of_the_season_is_found_in_the_menu() -> None:
    archives = '<a href="https://www.theatredupontneuf.fr/spectacles/">Archives</a>'
    menu = f'{archives}<a href="{URL}">SPECTACLES Saison 26-27</a>'
    assert find_season(menu) == URL
    with pytest.raises(ValueError, match="No page"):
        find_season("<p>Bonjour</p>")


@pytest.mark.parametrize("page", ["<p>Bonjour</p>", make_page("bientôt")])
def test_a_changed_page_is_a_failure(page: str) -> None:
    with pytest.raises(ValueError, match=r"No (season|performance)"):
        read_season(page, URL)
