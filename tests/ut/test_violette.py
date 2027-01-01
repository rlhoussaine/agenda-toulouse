"""Unit tests for the Théâtre de la Violette."""

from datetime import datetime

import httpx
import pytest

from agenda_toulouse.collectors.violette import collect, read_month
from agenda_toulouse.models import PARIS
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


def test_month_without_day_is_an_error() -> None:
    with pytest.raises(ValueError, match="No day"):
        read_month("<h1>Nouvelle présentation</h1>", "2027-01")


def collect_from(calendar: str) -> list[str]:
    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, text=MONTH if request.url.params else calendar)

    with PoliteClient(delay=0, transport=httpx.MockTransport(answer)) as client:
        return [event.title for event in collect(client)]


def test_every_month_is_read_except_past_days() -> None:
    links = [
        f'<a href="calendrier.html?voirmois={month}">…</a>' for month in ("2020-01", "2099-05")
    ]
    assert collect_from("".join(links)) == ["La banquise", "Tressages"]


def test_calendar_without_month_is_an_error() -> None:
    with pytest.raises(ValueError, match="No month"):
        collect_from("<h1>Nouvelle présentation</h1>")
