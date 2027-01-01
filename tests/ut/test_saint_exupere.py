"""Unit tests for the church Saint-Exupère."""

from datetime import date

import httpx
import pytest

from agenda_toulouse.collectors.saint_exupere import collect, read_agenda
from agenda_toulouse.web import PoliteClient

pytestmark = pytest.mark.unit


def block(when: str, place: str = "Eglise Saint-Exupère") -> str:
    return f"""
    <a class="wpem-event-action-url" href="https://www.baroquetoulouse.com/bwv-101/">
      <h3 class="wpem-heading-text">Cantate BWV 101</h3>
      <span class="wpem-event-date-time-text"> {when} </span>
      <span class="wpem-event-location-text"> {place} </span>
    </a>"""


def test_only_next_events_in_the_church_are_read() -> None:
    page = block("25-04-2027 à 17:00") + block("06-12-2026 à 17:00 - 06-12-2026 à 19:30")
    page += block("05-06-2027 - 07-06-2027", "Toulouse")
    [event] = read_agenda(page, date(2027, 1, 2))
    assert event.title == "Cantate BWV 101 – Ensemble Baroque de Toulouse"
    assert event.starts_at.isoformat() == "2027-04-25T17:00:00+02:00"


def test_changed_page_is_a_failure() -> None:
    transport = httpx.MockTransport(lambda _: httpx.Response(200, text="<p>Bonjour</p>"))
    with (
        PoliteClient(delay=0, transport=transport) as client,
        pytest.raises(ValueError, match="No event"),
    ):
        collect(client)
