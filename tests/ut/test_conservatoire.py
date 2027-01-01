"""Unit tests for the conservatory."""

from datetime import datetime

import httpx
import pytest

from agenda_toulouse.collectors.conservatoire import collect
from agenda_toulouse.models import PARIS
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
