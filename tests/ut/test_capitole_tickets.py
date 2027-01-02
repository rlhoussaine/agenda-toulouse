"""Unit tests for the ticket office of the Théâtre du Capitole and of the orchestra."""

from datetime import datetime

import httpx
import pytest

from agenda_toulouse.models import PARIS, Seats
from agenda_toulouse.readers.capitole_tickets import (
    WEBSITE,
    TicketOffice,
    read_performances,
    read_sold_out_shows,
)
from agenda_toulouse.web import PoliteClient

pytestmark = pytest.mark.unit

SHOWS = """
<section class="product" id="prod_1"><p class="buy_unavailable">Epuisé</p></section>
<section class="product" id="prod_2"><span class="button">Acheter</span></section>
"""
FIRST = datetime(2027, 4, 23, 19, 30, tzinfo=PARIS)
SECOND = datetime(2027, 4, 25, 15, 0, tzinfo=PARIS)
THIRD = datetime(2027, 4, 27, 19, 30, tzinfo=PARIS)


def block(start: datetime, state: str) -> str:
    return f"""
    <li class="performance">
      <span class="availability {state} availability_ribbon"></span>
      <div data-date="{start:%Y-%m-%d}"><span class="time">{start:%H:%M}</span></div>
      <div class="availability always_display"></div>
    </li>"""


SHOW = block(FIRST, "limited") + block(SECOND, "available") + block(THIRD, "sold_out")


def read(
    *links: str, performances: tuple[datetime, ...] = (FIRST, SECOND), status: int = 200
) -> tuple[list[dict[datetime, Seats]], list[str]]:
    """Return what is read for each link, and the pages that were asked for."""
    asked = []

    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        asked.append(request.url.path)
        return httpx.Response(status, text=SHOWS if "list" in request.url.path else SHOW)

    with PoliteClient(delay=0, transport=httpx.MockTransport(answer)) as client:
        office = TicketOffice(client)
        return [office.read_seats(link, performances) for link in links], asked


def link(show: int) -> str:
    return f"{WEBSITE}/selection/event/date?productId={show}"


def test_only_performances_short_of_seats_are_returned() -> None:
    assert read_performances(SHOW) == {FIRST: Seats.FEW_LEFT, THIRD: Seats.SOLD_OUT}


def test_sold_out_shows_are_read() -> None:
    assert read_sold_out_shows(SHOWS) == {"1"}


def test_show_sold_out_needs_no_other_page() -> None:
    seats, asked = read(link(1))
    assert seats == [dict.fromkeys((FIRST, SECOND), Seats.SOLD_OUT)]
    assert asked == ["/list/events"]


def test_list_is_read_once() -> None:
    seats, asked = read(link(2), link(1))
    assert seats[0] == {FIRST: Seats.FEW_LEFT, THIRD: Seats.SOLD_OUT}
    assert asked == ["/list/events", "/selection/event/date"]


def test_single_performance_does_not_open_the_seat_map() -> None:
    assert read(link(2), performances=(FIRST,)) == ([{}], ["/list/events"])


def test_other_ticket_office_is_not_read() -> None:
    assert read("https://example.org/billets") == ([{}], [])


def test_seats_are_unknown_when_the_ticket_office_is_down() -> None:
    assert read(link(1), link(2), status=503) == ([{}, {}], ["/list/events"])


@pytest.mark.parametrize("reader", [read_performances, read_sold_out_shows])
def test_changed_page_is_an_error(reader: object) -> None:
    assert callable(reader)
    with pytest.raises(ValueError, match="found on the ticket office"):
        reader("<h1>Nouvelle présentation</h1>")


def test_unknown_state_is_an_error() -> None:
    with pytest.raises(ValueError, match="unpack"):
        read_performances(block(FIRST, "bientot"))
