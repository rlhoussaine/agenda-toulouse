"""Unit tests for the reader of schema.org data."""

import json

import pytest

from agenda_toulouse.models import Category, TimedEvent
from agenda_toulouse.readers.schema_org import read_events

pytestmark = pytest.mark.unit

SCREENING = {
    "@type": "ScreeningEvent",
    "name": "L'Arche de Noé",
    "url": "https://example.org/films/l-arche-de-noe",
    "startDate": "2027-01-02T10:00:00+01:00",
    "eventStatus": "https://schema.org/EventScheduled",
}


def read(*contents: object) -> list[TimedEvent]:
    scripts = (f'<script type="application/ld+json">{json.dumps(c)}</script>' for c in contents)
    return read_events(
        "".join(scripts), event_type="ScreeningEvent", venue="salle", category=Category.CINEMA
    )


@pytest.mark.parametrize(
    "content",
    [SCREENING, [SCREENING], {"@graph": [{"@type": "Movie", "name": "Autre"}, SCREENING]}],
    ids=["alone", "list", "graph"],
)
def test_the_event_is_found(content: object) -> None:
    [event] = read({"@type": "WebPage"}, content)
    assert event.title == "L'Arche de Noé"
    assert event.starts_at.isoformat() == "2027-01-02T10:00:00+01:00"


@pytest.mark.parametrize("status", ["EventCancelled", "EventPostponed"])
def test_a_cancelled_event_is_skipped(status: str) -> None:
    assert read(SCREENING | {"eventStatus": f"https://schema.org/{status}"}) == []


def test_a_page_without_data_is_a_failure() -> None:
    with pytest.raises(ValueError, match=r"schema\.org"):
        read()
