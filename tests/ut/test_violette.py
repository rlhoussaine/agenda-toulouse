"""Unit tests for the Théâtre de la Violette."""

from datetime import datetime

import httpx
import pytest

from agenda_toulouse.collectors.violette import collect, read_month, read_seats
from agenda_toulouse.models import PARIS, Event, Seats, TimedEvent
from agenda_toulouse.web import PoliteClient

pytestmark = pytest.mark.unit

MONTH = """
<div class="jour"><div class="numero"><span class="jourSem">vendredi </span>1</div></div>
<div class="jour"><div class="numero"><span class="jourSem">samedi </span>2</div>
  <div class="calEvent enfants"><a href="spectacle.html?id=471&s=3923">
    <span class="eventTime">10h45</span> <span class="eventTitle">La banquise</a></span></div>
  <div class="calEvent adultes"><a href="spectacle.html?id=12&s=1">
    <span class="eventTime">20h00</span> <span class="eventTitle">Tressages</a></span></div>
</div>"""


def test_performances_of_a_month_are_read() -> None:
    first, second = read_month(MONTH, "2027-01")
    assert (first.title, second.title) == ("La banquise", "Tressages")
    assert first.starts_at == datetime(2027, 1, 2, 10, 45, tzinfo=PARIS)
    assert str(first.url) == "https://www.theatredelaviolette.com/spectacle.html?id=471&s=3923"


def test_performance_already_started_is_ignored() -> None:
    started = """<div class="jour ceJour"><div class="numero">2</div>
      <div class="calEvent passe"><span class="eventTime">10h45</span>
      <span class="eventTitle">La banquise</span></div></div>"""
    assert read_month(started, "2027-01") == []


def test_month_without_day_is_an_error() -> None:
    with pytest.raises(ValueError, match="No day"):
        read_month("<h1>Nouvelle présentation</h1>", "2027-01")


SHOW = """
<select name="seance">
  <option value="3923">sam. 2 janv. à 10h45 - COMPLET</option>
  <option value="3924">sam. 2 janv. à 16h30</option>
  <option value="3925">dim. 3 janv. à 10h45 / 2 places restantes</option>
</select>"""


def test_seats_of_a_show_are_read() -> None:
    assert read_seats(SHOW) == {"3923": Seats.SOLD_OUT, "3925": Seats.FEW_LEFT}


def collect_from(calendar: str) -> list[Event]:
    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        if request.url.path == "/spectacle.html":
            is_known = request.url.params["id"] == "471"
            return httpx.Response(200, text=SHOW) if is_known else httpx.Response(500)
        return httpx.Response(200, text=MONTH if request.url.params else calendar)

    with PoliteClient(delay=0, transport=httpx.MockTransport(answer)) as client:
        return list(collect(client))


def test_every_month_is_read_except_past_days() -> None:
    links = [
        f'<a href="calendrier.html?voirmois={month}">…</a>' for month in ("2020-01", "2099-05")
    ]
    events = collect_from("".join(links))
    assert [event.title for event in events] == ["La banquise", "Tressages"]
    # The page of the second show is down: its date is kept, its seats are unknown.
    assert [event.seats for event in events if isinstance(event, TimedEvent)] == [
        Seats.SOLD_OUT,
        None,
    ]


def test_calendar_without_month_is_an_error() -> None:
    with pytest.raises(ValueError, match="No month"):
        collect_from("<h1>Nouvelle présentation</h1>")
