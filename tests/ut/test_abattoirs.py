"""Unit tests for the exhibitions and the agenda of the Abattoirs."""

import json

import httpx
import pytest

from agenda_toulouse.collectors.abattoirs import collect, read_agenda, read_exhibitions
from agenda_toulouse.models import Category, PeriodEvent, TimedEvent
from agenda_toulouse.web import PoliteClient

pytestmark = pytest.mark.unit


def make_page(name: str, day: str, sentence: str, *types: str) -> str:
    item = {
        "titre": "Joan Miró",
        "url": "https://www.lesabattoirs.org/x/",
        "date": f'<time datetime="{day}">{sentence}</time>',
        "type": types,
    }
    return f"<script>window.{name} = {json.dumps([item])};\nlet x = 1;</script>"


def test_an_exhibition() -> None:
    page = make_page("expositions", "2026-10-03", "Du 3 octobre 2026 au 7 mars 2027")
    [event] = read_exhibitions(page)
    assert isinstance(event, PeriodEvent)
    assert event.category == Category.EXHIBITION
    assert (str(event.first_day), str(event.last_day)) == ("2026-10-03", "2027-03-07")


def test_a_visit_with_a_wrong_year_in_the_sentence() -> None:
    page = make_page(
        "agenda", "2027-01-13", "Mercredi 13 janvier 2026 de 15h à 16h30", "Visite guidée"
    )
    [event] = read_agenda(page)
    assert isinstance(event, TimedEvent)
    assert event.category == Category.VISIT
    assert event.starts_at.isoformat() == "2027-01-13T15:00:00+01:00"


def test_a_day_without_a_time() -> None:
    [event] = read_agenda(make_page("agenda", "2027-01-13", "Mercredi 13 janvier 2027", "Fête"))
    assert isinstance(event, PeriodEvent)
    assert event.category == Category.OTHER
    assert event.first_day == event.last_day


def test_a_changed_page_is_a_failure() -> None:
    with pytest.raises(ValueError, match="unpack"):
        read_agenda("<p>Bonjour</p>")


def test_all_pages_are_read() -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        name = "agenda" if "agenda" in request.url.path else "expositions"
        return httpx.Response(200, text=make_page(name, "2027-01-13", "13 janvier 2027 à 18h"))

    with PoliteClient(delay=0, transport=httpx.MockTransport(answer)) as client:
        assert [event.category for event in collect(client)] == [
            Category.EXHIBITION,
            Category.EXHIBITION,
            Category.OTHER,
        ]
