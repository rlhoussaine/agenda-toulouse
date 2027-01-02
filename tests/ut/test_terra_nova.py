"""Unit tests for the Librairie Terra Nova."""

from datetime import datetime

import pytest

from agenda_toulouse.collectors.terra_nova import read_calendar
from agenda_toulouse.models import PARIS, Category, TimedEvent

pytestmark = pytest.mark.unit


def make_calendar(*titles: str) -> str:
    meetings = "".join(
        "BEGIN:VEVENT\r\n"
        "UID:https://toulouse.demosphere.net/rv/36789\r\n"
        "DTSTART:20270122T180000Z\r\n"
        "LOCATION:Toulouse 31000\\, \\nLibrairie Terra Nova \\n18 rue Gambetta \\n31000 \r\n"
        " Toulouse\r\n"
        f"SUMMARY:{title}\r\n"
        "URL:https://toulouse.demosphere.net/rv/36789\r\n"
        "END:VEVENT\r\n"
        for title in titles
    )
    return f"BEGIN:VCALENDAR\r\nVERSION:2.0\r\n{meetings}END:VCALENDAR\r\n"


def test_meeting_is_read_at_the_time_of_toulouse() -> None:
    [event] = read_calendar(make_calendar("Politiser nos solitudes"))
    assert isinstance(event, TimedEvent)
    assert event.title == "Politiser nos solitudes"
    assert event.category is Category.TALK
    assert str(event.url) == "https://toulouse.demosphere.net/rv/36789"
    assert event.starts_at == datetime(2027, 1, 22, 19, tzinfo=PARIS)


def test_cut_line_and_escaped_comma_are_restored() -> None:
    [event] = read_calendar(make_calendar("Rencontre avec Alice\\, Alain Mar\r\n com"))
    assert event.title == "Rencontre avec Alice, Alain Marcom"


def test_cancelled_meeting_is_ignored() -> None:
    calendar = make_calendar("Atelier d'écriture", "L'eau - RENCONTRE ANNULÉE !!")
    [event] = read_calendar(calendar)
    assert event.category is Category.WORKSHOP


def test_calendar_can_be_empty() -> None:
    assert read_calendar(make_calendar()) == []


def test_another_page_is_an_error() -> None:
    with pytest.raises(ValueError, match="No calendar"):
        read_calendar("<html></html>")
