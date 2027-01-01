"""Unit tests for the Comédie de la Roseraie."""

from datetime import datetime

import httpx
import pytest

from agenda_toulouse.collectors.roseraie import collect, read_shows
from agenda_toulouse.models import PARIS, Category, TimedEvent
from agenda_toulouse.web import PoliteClient

pytestmark = pytest.mark.unit


def show(title: str, genre: str = "comedie", attributes: str = "") -> str:
    return f"""
    <div class="ddr-show-cell" data-genre="{genre}" {attributes}>
      <a class="ddr-card-link" href="https://comediedelaroseraie.fr/spectacles/exemple/"></a>
      <a class="ddr-card-titlelink" href="https://comediedelaroseraie.fr/spectacles/exemple/">
        <h3>{title}</h3>
      </a>
    </div>"""


def test_performances_of_the_shows_given_here_are_read() -> None:
    page = show("Avis &#038; critiques") + show("En tournée", attributes='data-offsite="1"')
    api_pages = [
        ["Avis &#038; critiques — 15 avril 2099 · 20h00", "En tournée — 13 février 2099 · 20h00"],
        [
            "Avis &#038; critiques — 1 mai 2020 · 21h00",
            "Avis &#038; critiques — 2026-10-23 15:00:00",
            "Hors programme — 15 avril 2099 · 20h00",
        ],
    ]

    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        if not request.url.path.startswith("/wp-json/"):
            return httpx.Response(200, text=page)
        titles = api_pages[int(request.url.params["page"]) - 1]
        performances = [{"title": {"rendered": title}} for title in titles]
        return httpx.Response(200, json=performances, headers={"X-WP-TotalPages": "2"})

    with PoliteClient(delay=0, transport=httpx.MockTransport(answer)) as client:
        (event,) = collect(client)
    assert isinstance(event, TimedEvent)
    assert event.title == "Avis & critiques"
    assert event.category is Category.THEATRE
    assert event.starts_at == datetime(2099, 4, 15, 20, 0, tzinfo=PARIS)
    assert str(event.url) == "https://comediedelaroseraie.fr/spectacles/exemple/"


def test_stand_up_is_comedy() -> None:
    shows = read_shows(show("Seule", "stand-up seul-en-scene"))
    assert shows["Seule"]["category"] is Category.COMEDY


def test_changed_page_is_an_error() -> None:
    with pytest.raises(ValueError, match="No show"):
        read_shows("<h1>Nouvelle présentation du site</h1>")
