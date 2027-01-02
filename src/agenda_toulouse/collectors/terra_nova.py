"""Librairie Terra Nova: https://www.librairie-terranova.fr.

Robots cannot read its website. But the bookshop sends its meetings to Démosphère, the
agenda of the associations of Toulouse, which offers calendar feeds to other websites
(https://toulouse.demosphere.net/aide-ical)::

    BEGIN:VEVENT
    DTSTART:20270122T180000Z
    SUMMARY:Politiser nos solitudes : rencontre avec Alice Raybaud
    URL:https://toulouse.demosphere.net/rv/36789
    END:VEVENT

A long line is cut, and the next one then starts with a space.
"""

import re
from collections.abc import Sequence
from datetime import UTC, datetime

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import Category, Event, TimedEvent, Venue
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "librairie-terra-nova",
        "name": "Librairie Terra Nova",
        "address": "18 rue Léon Gambetta, 31000 Toulouse",
        "latitude": 43.6026,
        "longitude": 1.4413,
        "website": "https://www.librairie-terranova.fr",
        "has_books": True,
    }
)
# Place 125 of Démosphère is the bookshop.
CALENDAR = "https://toulouse.demosphere.net/events.ics?selectPlaceReferenceId=125"

_MEETING = re.compile(r"BEGIN:VEVENT\n(.*?)END:VEVENT", re.DOTALL)
_CANCELLED = re.compile(r"\bannul[ée]", re.IGNORECASE)


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the coming meetings."""
    return read_calendar(client.get(CALENDAR).text)


def read_calendar(calendar: str) -> list[Event]:
    """Read the meetings of a calendar, without the cancelled ones.

    Raises:
        ValueError: If this is not a calendar, which means that the address has changed.
    """
    if not calendar.startswith("BEGIN:VCALENDAR"):
        msg = f"No calendar found on {CALENDAR}"
        raise ValueError(msg)
    lines = calendar.replace("\r\n", "\n").replace("\n ", "")
    meetings = [_read_meeting(text) for text in _MEETING.findall(lines)]
    return [meeting for meeting in meetings if not _CANCELLED.search(meeting.title)]


def _read_meeting(text: str) -> TimedEvent:
    fields = dict(line.split(":", maxsplit=1) for line in text.splitlines())
    title = re.sub(r"\\([,;\\])", r"\1", fields["SUMMARY"])
    start = datetime.strptime(fields["DTSTART"], "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
    return TimedEvent.model_validate(
        {
            "venue": VENUE.slug,
            "title": " ".join(title.split()),
            "category": Category.WORKSHOP if "atelier" in title.lower() else Category.TALK,
            "url": fields["URL"],
            "starts_at": start,
        }
    )


COLLECTOR = Collector(venue=VENUE, collect=collect)
