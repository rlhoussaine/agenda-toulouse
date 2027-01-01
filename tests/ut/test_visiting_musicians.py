"""Unit tests for the musicians who play in several places."""

from datetime import datetime

import httpx
import pytest

from agenda_toulouse.models import PARIS, Event, TimedEvent
from agenda_toulouse.readers.visiting_musicians import (
    CHAMBER_ORCHESTRA,
    CLEFS,
    add_visitors,
    read_chamber_orchestra,
    read_toulouse_guitare,
)
from agenda_toulouse.web import PoliteClient

pytestmark = pytest.mark.unit

ORCHESTRA_PAGE = """
<li class="laDate"><a href="https://www.orchestredechambredetoulouse.fr/concert/follia/">
  <p>Saison musicale</p><h2>La Follia</h2>
  <div class="lesDates">
    <div><p>lundi 1er février 2099</p><p>14h00 &amp; 20h30 • L&#8217;Escale, Tournefeuille</p></div>
    <div><p>lundi 8 et mardi 9 février 2099</p>
         <p>20h30 • Auditorium St-Pierre-des-Cuisines, Toulouse</p></div>
  </div></a></li>"""
CLEFS_PAGE = f"""
<a href="{CLEFS}">Programmation</a>
<a href="{CLEFS}truite/">Truite</a> <a href="{CLEFS}truite/">En savoir plus</a>"""
CLEFS_CONCERT = """
<h3>Truite en Seine</h3><h4>Lundi 22 février 2099<br>à 20h00</h4>
<h5>Auditorium Saint-Pierre des cuisines</h5><h5>Franz Schubert</h5>"""
GUITAR_PAGE = """
<div class="box"><p>Concerts Saison 2026 - 2027</p></div>
<div class="box"><p><b>Duo Mélis</b></p><p>Dimanche 24/01/</p><p>2099 . 17h00</p>
  <p>Auditorium Saint-Pierre-des-Cuisines</p></div>
<div class="box"><p><b>Ana Vidovic</b></p><p>Dimanche 29/11/</p><p>2026 . 19h00</p>
  <p>Auditorium Saint-Pierre-des-Cuisines</p></div>"""


def answer(request: httpx.Request) -> httpx.Response:
    pages = {
        CHAMBER_ORCHESTRA: ORCHESTRA_PAGE,
        CLEFS: CLEFS_PAGE,
        f"{CLEFS}truite/": CLEFS_CONCERT,
        "https://www.toulouseguitare.fr/page/155127-concerts": GUITAR_PAGE,
    }
    if request.url.path == "/robots.txt":
        return httpx.Response(404)
    return httpx.Response(200, text=pages[str(request.url)])


def test_visitors_are_added_to_the_events_of_the_place() -> None:
    known = TimedEvent.model_validate(
        {
            "venue": "saint-pierre",
            "title": "Concert du lundi",
            "category": "concert",
            "url": "https://example.org",
            "starts_at": datetime(2099, 2, 8, 20, 30, tzinfo=PARIS),
        }
    )
    with PoliteClient(delay=0, transport=httpx.MockTransport(answer)) as client:
        events: list[Event] = add_visitors([known], client, venue="saint-pierre", place="cuisines")
    assert [
        (event.title, f"{event.starts_at:%d/%m %H:%M}")
        for event in events
        if isinstance(event, TimedEvent)
    ] == [
        ("Concert du lundi", "08/02 20:30"),
        ("La Follia – Orchestre de Chambre de Toulouse", "09/02 20:30"),
        ("Truite en Seine", "22/02 20:00"),
        ("Duo Mélis", "24/01 17:00"),
    ]


def test_two_performances_on_the_same_day() -> None:
    first, second, *_ = read_chamber_orchestra(ORCHESTRA_PAGE)
    assert (first.starts_at.hour, second.starts_at.hour) == (14, 20)
    assert first.place.endswith("Escale, Tournefeuille")


def test_changed_page_is_a_failure() -> None:
    with pytest.raises(ValueError, match="has changed"):
        read_toulouse_guitare("<p>Bonjour</p>")
