"""Unit tests for the programme of the Rex."""

from datetime import date

import pytest

from agenda_toulouse.collectors.rex import read_programme
from agenda_toulouse.models import PeriodEvent, TimedEvent

pytestmark = pytest.mark.unit


def make_page(*dates: str) -> str:
    spans = "".join(f'<span class="date_list">{text}</span>' for text in dates)
    return f"""
    <li class="style-rap concert"><div class="infosW">
      <a href="https://www.lerextoulouse.com/fr/programmation/a2h/"><span class="infos">{spans}
        <span class="artiste">A2H <span class="styles_list">(hip-hop|rap)</span></span></span></a>
    </div></li>"""


def test_a_concert_is_read_without_its_styles() -> None:
    [event] = read_programme(make_page("ven 5 mars 2027 - 19H30"))
    assert isinstance(event, TimedEvent)
    assert event.title == "A2H"
    assert event.starts_at.isoformat() == "2027-03-05T19:30:00+01:00"


def test_a_festival_is_a_period() -> None:
    [event] = read_programme(
        make_page("Du jeu 4 février 2027 - 23H00", "Au dim 7 février 2027 - 05H30")
    )
    assert isinstance(event, PeriodEvent)
    assert (event.first_day, event.last_day) == (date(2027, 2, 4), date(2027, 2, 7))


@pytest.mark.parametrize("page", ["<p>Bonjour</p>", make_page("bientôt"), make_page()])
def test_a_changed_page_is_a_failure(page: str) -> None:
    with pytest.raises(ValueError):  # noqa: PT011
        read_programme(page)
