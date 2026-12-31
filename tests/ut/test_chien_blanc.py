"""Unit tests for the programme of the Théâtre du Chien Blanc."""

import pytest

from agenda_toulouse.collectors.chien_blanc import PROGRAMME, read_programme

pytestmark = pytest.mark.unit

LINK = "https://www.theatreduchienblanc.fr/spectacle/mon-chien-stupide/"
SHOWS = [{"id": 12, "link": LINK}]


def make_article(dates: str, number: int = 12) -> str:
    return f"""
    <article class="elementor-post post-{number} spectacle">
      <p>Mon Chien Stupide</p><span>Réservations ouvertes</span>{dates}
    </article>"""


def test_a_show_is_a_period() -> None:
    page = make_article("<b>du 7 janvier 2027</b> <b>au 16 janvier 2027</b>")
    [event] = read_programme(page, SHOWS)
    assert event.title == "Mon Chien Stupide"
    assert (event.first_day.isoformat(), event.last_day.isoformat()) == ("2027-01-07", "2027-01-16")
    assert str(event.url) == LINK


def test_a_single_day() -> None:
    [event] = read_programme(make_article("le 1er mars 2027"), SHOWS)
    assert event.first_day == event.last_day


def test_a_show_without_its_own_page_links_to_the_programme() -> None:
    [event] = read_programme(make_article("le 1er mars 2027", number=99), SHOWS)
    assert str(event.url) == PROGRAMME


def test_a_changed_page_is_a_failure() -> None:
    with pytest.raises(ValueError, match="No show"):
        read_programme("<p>Bonjour</p>", SHOWS)
    with pytest.raises(ValueError, match="No dates"):
        read_programme(make_article("bientôt"), SHOWS)
