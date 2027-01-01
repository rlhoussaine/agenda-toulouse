"""Unit tests for the conservatory."""

from datetime import datetime

import httpx
import pytest

from agenda_toulouse.collectors.conservatoire import collect, collect_saint_pierre
from agenda_toulouse.models import PARIS, Event, TimedEvent
from agenda_toulouse.readers import city_agenda
from agenda_toulouse.web import PoliteClient

pytestmark = pytest.mark.unit


def test_concerts_for_schools_are_skipped() -> None:
    start = int(datetime(2099, 5, 1, 20, 0, tzinfo=PARIS).timestamp())
    concerts = [
        {
            "link": "http://conservatoire.toulouse.fr/concert/",
            "title": {"rendered": title},
            "meta": {
                "onct-event-timestamp": start,
                "onct-event-end-timestamp": start + 3600,
                "onct-event-duration": 3600,
            },
            "onct-event-type": [40],
        }
        for title in ("Concert Scolaire Play Music", "Concert tôt")
    ]

    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, json=concerts, headers={"X-WP-TotalPages": "1"})

    with PoliteClient(delay=0, transport=httpx.MockTransport(answer)) as client:
        events = collect(client, place="143", slug="saint-pierre-des-cuisines")
    assert [event.title for event in events] == ["Concert tôt"]


def test_other_musicians_are_added_to_the_concerts_of_the_conservatory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def concert(title: str, hour: int) -> Event:
        return TimedEvent.model_validate(
            {
                "venue": "saint-pierre-des-cuisines",
                "title": title,
                "category": "concert",
                "url": "https://example.org",
                "starts_at": datetime(2099, 5, 1, hour, tzinfo=PARIS),
            }
        )

    monkeypatch.setattr(
        "agenda_toulouse.collectors.conservatoire.collect",
        lambda _client, **_: [concert("Concert tôt", 18)],
    )
    monkeypatch.setattr(
        city_agenda,
        "read_events",
        lambda _client, **_: [concert("Concert", 18), concert("Poème", 20), concert("Bis", 20)],
    )
    with PoliteClient(delay=0) as client:
        events = collect_saint_pierre(client)
    assert [event.title for event in events] == ["Concert tôt", "Poème"]
