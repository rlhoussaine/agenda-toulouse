"""Unit tests for the Vent des Signes."""

from datetime import date

import pytest

from agenda_toulouse.collectors.vent_des_signes import read_agenda
from agenda_toulouse.models import Category

pytestmark = pytest.mark.unit

TODAY = date(2027, 1, 1)


def article(
    dates: str,
    *,
    day_after: str = "18/03/2027",
    genre: str = "In a landscape",
    author: str = "Sara Lehad",
    place: str = "Le Vent des Signes (Toulouse)",
) -> str:
    return f"""
    <!--1800230400{day_after}-->
    <article><a href="https://www.leventdessignes.fr/class/exemple/" class="post-link">
      <div class="event-genre">{genre}</div><div class="event-title">Concert</div>
      <div class="event-auteur">{author}</div><div class="event-dates">{dates}</div>
      <div class="event-lieu">{place}</div>
    </a></article>"""


@pytest.mark.parametrize(
    ("dates", "day_after", "expected"),
    [
        ("17 mars / 19h ", "18/03/2027", "2027-03-17 19:00"),
        ("25 avril/ 14h - 18h", "27/04/2027", "2027-04-25 14:00"),
        ("2 fév | 20h30", "03/02/2027", "2027-02-02 20:30"),
        ("31 déc / 19h", "01/01/2028", "2027-12-31 19:00"),
    ],
)
def test_date_and_time_are_read(dates: str, day_after: str, expected: str) -> None:
    (event,) = read_agenda(article(dates, day_after=day_after), TODAY)
    assert f"{event.starts_at:%Y-%m-%d %H:%M}" == expected


def test_title_has_the_author_and_category_comes_from_the_genre() -> None:
    page = article("17 mars / 19h") + article("17 mars / 19h", genre="Restitution", author="")
    concert, other = read_agenda(page, TODAY)
    assert (concert.title, concert.category) == ("Concert – Sara Lehad", Category.CONCERT)
    assert (other.title, other.category) == ("Concert", Category.OTHER)


@pytest.mark.parametrize(
    "page",
    [
        article("25 jan > 2 fév", genre="Résidence"),
        article("17 mars / 19h", place="GMEA (Albi)"),
        article("16 déc / 19h", day_after="17/12/2026"),
    ],
    ids=["residency", "elsewhere", "past"],
)
def test_other_events_are_skipped(page: str) -> None:
    assert read_agenda(page, TODAY) == []


def test_changed_page_is_an_error() -> None:
    with pytest.raises(ValueError, match="No event"):
        read_agenda("<h1>Nouvelle présentation</h1>", TODAY)
