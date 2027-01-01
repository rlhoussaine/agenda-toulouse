"""Unit tests for the Grenier Théâtre."""

import httpx
import pytest

from agenda_toulouse.collectors.grenier_theatre import collect
from agenda_toulouse.models import TimedEvent
from agenda_toulouse.web import PoliteClient

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Ulysse : le Retour &#8211; Jeu 4 fév 2027 &#8211; 20h30", ["Ulysse : le Retour 20:30"]),
        ("Marius &#8211; Dim 1er avril 2027 – 16h00", ["Marius 16:00"]),
        ("Marius &#8211; Jeu 4 fév 2027 &#8211; complet", ["Marius 08:00"]),
        ("Marius &#8211; Vend 2 avril 2027 &#8211; Annulé", []),
        ("Portes ouvertes", ["Portes ouvertes 08:00"]),
    ],
    ids=["usual", "first of the month", "no time", "cancelled", "other title"],
)
def test_time_comes_from_the_title(title: str, expected: list[str]) -> None:
    performance = {
        "title": title,
        "url": "https://www.greniertheatre.org/nos-pieces/exemple/",
        "all_day": False,
        "start_date": "2027-02-04 08:00:00",
        "end_date": "2027-02-04 17:00:00",
    }

    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, json={"events": [performance], "total_pages": 1})

    with PoliteClient(delay=0, transport=httpx.MockTransport(answer)) as client:
        events = [event for event in collect(client) if isinstance(event, TimedEvent)]
    assert [f"{event.title} {event.starts_at:%H:%M}" for event in events] == expected
