"""Unit tests for the cinemas read on their own web pages."""

import httpx
import pytest

from agenda_toulouse.collectors import abc, american_cosmograph, cinematheque, utopia
from agenda_toulouse.models import Event, TimedEvent
from agenda_toulouse.web import PoliteClient

pytestmark = pytest.mark.unit


def client_for(pages: dict[str, str]) -> PoliteClient:
    """Return a client for a website made of these pages. All others are missing."""

    def answer(request: httpx.Request) -> httpx.Response:
        page = pages.get(request.url.raw_path.decode())
        return httpx.Response(404) if page is None else httpx.Response(200, text=page)

    return PoliteClient(delay=0, transport=httpx.MockTransport(answer))


def summarize(events: list[TimedEvent] | list[Event]) -> list[tuple[str, str]]:
    return [
        (f"{event.starts_at:%Y-%m-%d %H:%M}", event.title)
        for event in events
        if isinstance(event, TimedEvent)
    ]


# Cinémathèque


def make_agenda(date: str = "Jeudi<br>07 janvier 2027<br>") -> str:
    return f"""
    <div class="cms-container"><div class="timetable-item">
      <div class="timetable-item-date">
        <div class="hidden-xs hidden-sm">
          <div class="timetable-item-start-time"> 19h00 </div>
          {date}<div class="timetable-item-room">→ Salle 1</div>
        </div>
        <div class="visible-xs-block">jeudi 07 janvier, 19h00</div>
      </div>
      <div class="timetable-item-title">
        <a href="/programmation/projections/1"><p>Naissance  des <i>pieuvres</i></p></a>
      </div>
    </div></div>"""


def test_cinematheque_screening_is_read() -> None:
    [event] = cinematheque.read_agenda(make_agenda())
    assert summarize([event]) == [("2027-01-07 19:00", "Naissance des pieuvres")]
    assert str(event.url).endswith("toulouse.com/programmation/projections/1")


@pytest.mark.parametrize("page", ["<p>Bonjour</p>", make_agenda(date="Bientôt")])
def test_cinematheque_page_changed(page: str) -> None:
    with pytest.raises(ValueError):  # noqa: PT011
        cinematheque.read_agenda(page)


# American Cosmograph


def make_week(day: str, *times: str, following: str = "") -> str:
    blocks = "".join(
        f"""<li class="progseances-thumb">
          <p class="horaire_debut">Début du film : <strong>{time}</strong></p>
          <h3 class="filmTitle"><a href="/roma.html">ROMA</a></h3></li>"""
        for time in times
    )
    link = f'<a class="seance-next" href="{following}">Semaine suivante</a>' if following else ""
    return f'{link}<div class="progseances-daypane" id="day-{day}">{blocks}</div>'


def test_cosmograph_weeks_are_read_until_an_empty_one() -> None:
    pages = {
        "/les-horaires.html": make_week("2026-12-31", "11h00", "21h30", following="/?week=2"),
        "/?week=2": make_week("2027-01-07", "14h00", following="/?week=3"),
        "/?week=3": make_week("2027-01-14", following="/?week=4"),
    }
    with client_for(pages) as client:
        events = list(american_cosmograph.collect(client))
    assert summarize(events) == [
        ("2026-12-31 11:00", "ROMA"),
        ("2026-12-31 21:30", "ROMA"),
        ("2027-01-07 14:00", "ROMA"),
    ]


def test_cosmograph_page_changed() -> None:
    with pytest.raises(ValueError, match="No day"):
        american_cosmograph.read_week("<p>Bonjour</p>")


# ABC


def make_day(day: str, *times: str) -> str:
    sessions = "".join(f'<a class="session"><div class="stime">{time}</div></a>' for time in times)
    return f"""
    <div class="hdate"><a href="/horaires.html?d=2027-01-02">S 02</a></div>
    <div class="mediumfilm">
      <a href="/1-paper-tiger.html" class="poster"></a>
      <a href="/1-paper-tiger.html" class="title"><h2>Paper tiger</h2></a>
      <div class="sdate">
        <div class="day">{day}</div><div class="month">janvier 2027</div>{sessions}
      </div>
    </div>"""


def test_abc_reads_today_and_the_next_days() -> None:
    pages = {
        "/horaires.html": make_day("Vendredi 01"),  # the last screening has started
        "/horaires.html?d=2027-01-02": make_day("Samedi 02", "16:30", "20:45"),
    }
    with client_for(pages) as client:
        events = list(abc.collect(client))
    assert summarize(events) == [
        ("2027-01-02 16:30", "Paper tiger"),
        ("2027-01-02 20:45", "Paper tiger"),
    ]


def test_abc_page_changed() -> None:
    with pytest.raises(ValueError, match="other days"):
        abc.find_other_days("<p>Bonjour</p>")


# Utopia


def test_utopia_date_is_read_in_the_class() -> None:
    page = """
    <div class="horaire_complet_container tous horaire_2026-12-31_date active">
      <div class="horaire_complet_inner_left"><a href="/film?id=1"></a></div>
      <div class="horaire_complet_inner_right">
        <div>11:30</div>
        <div class="titre_horaire"><a href="/film?id=1">
          <b title="Le Noël d'Ernest et Célestine">Le Noël d'Er…</b></a></div>
        <div class="pays_film">France</div>
      </div>
    </div>"""
    [event] = utopia.read_timetable(page)
    assert summarize([event]) == [("2026-12-31 11:30", "Le Noël d'Ernest et Célestine")]
    assert str(event.url) == "https://toulouse.cinemas-utopia.org/film?id=1"


def test_utopia_page_changed() -> None:
    with pytest.raises(ValueError, match="No screening"):
        utopia.read_timetable("<p>Bonjour</p>")
