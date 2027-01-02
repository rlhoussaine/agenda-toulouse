"""Unit tests for Ombres Blanches Internationale."""

from datetime import datetime

import pytest

from agenda_toulouse.collectors.ombres_blanches import read_programme
from agenda_toulouse.models import PARIS, Category, TimedEvent

pytestmark = pytest.mark.unit


def make_block(place: str, kind: str = "Création littéraire") -> str:
    return f"""
    <li><a href="/en-attendant-le-marathon/faire-monde-ensemble">
      <time datetime="2027-01-28T17:30:00.000Z">18:30</time>
      <span>{kind}</span>
      <h4>Faire monde ensemble</h4>
      <div><span>Toulouse, <!-- -->{place}</span></div></a></li>"""


def test_only_events_at_the_bookshop_are_read() -> None:
    page = make_block("Espace Musset") + make_block("Ombres Blanches Internationale")
    [event] = read_programme(page)
    assert isinstance(event, TimedEvent)
    assert (event.title, event.category) == ("Faire monde ensemble", Category.TALK)
    assert event.starts_at == datetime(2027, 1, 28, 18, 30, tzinfo=PARIS)
    assert str(event.url) == (
        "https://www.lemarathondesmots.com/en-attendant-le-marathon/faire-monde-ensemble"
    )


def test_workshop_is_known_by_its_kind() -> None:
    [event] = read_programme(make_block("Ombres Blanches Internationale", "Atelier d'écriture"))
    assert event.category is Category.WORKSHOP


def test_no_event_in_any_place_is_an_error() -> None:
    with pytest.raises(ValueError, match="No event"):
        read_programme("<ul><li>Billetterie</li></ul>")
