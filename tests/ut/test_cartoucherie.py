"""Unit tests for the Halles de la Cartoucherie and La Cabane."""

import httpx
import pytest

from agenda_toulouse.collectors.cartoucherie import collect_halles, collect_la_cabane
from agenda_toulouse.models import Category
from agenda_toulouse.web import PoliteClient

pytestmark = pytest.mark.unit


def api_event(title: str, *categories: str, venue: object = (), description: str = "") -> dict:
    return {
        "title": title,
        "url": "https://halles-cartoucherie.fr/event/exemple/",
        "all_day": False,
        "start_date": "2027-01-22 19:30:00",
        "end_date": "2027-01-22 22:30:00",
        "categories": [{"name": name} for name in categories],
        "venue": venue,
        "description": description,
    }


def in_la_cabane(title: str, description: str = "") -> dict:
    return api_event(
        title, "Concert / Spectacle", venue={"venue": "La Cabane"}, description=description
    )


@pytest.fixture
def client() -> PoliteClient:
    """Client of a fake website with events in all the Halles."""
    events = [
        in_la_cabane("Un groupe", "<p>Son premier Album, non sans humour</p>"),
        in_la_cabane("Une humoriste", "<p>Une humoriste à ne pas rater</p>"),
        in_la_cabane("Une surprise"),
        api_event("DJ set", "Concert / Spectacle", "Gratuit", venue={"venue": "10 place"}),
        api_event("Un match", "Gratuit", "Sport / Démo"),
        api_event("Nouvel an", "Food", "Temps Fort"),
        api_event("Sans catégorie connue", "Gratuit"),
        api_event("Un festival", "En famille", "Festival"),
    ]

    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, json={"events": events, "total_pages": 1})

    return PoliteClient(delay=0, transport=httpx.MockTransport(answer))


def test_la_cabane_has_its_own_events_sorted_by_their_description(client: PoliteClient) -> None:
    assert [(event.title, event.category) for event in collect_la_cabane(client)] == [
        ("Un groupe", Category.CONCERT),
        ("Une humoriste", Category.COMEDY),
        ("Une surprise", Category.OTHER),
    ]


def test_halles_only_have_the_other_cultural_events(client: PoliteClient) -> None:
    assert [(event.title, event.category) for event in collect_halles(client)] == [
        ("DJ set", Category.CONCERT),
        ("Un festival", Category.FESTIVAL),
    ]
