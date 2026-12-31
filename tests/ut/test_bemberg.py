"""Unit tests for the agenda of the Fondation Bemberg."""

import httpx
import pytest

from agenda_toulouse.collectors.bemberg import collect, read_agenda
from agenda_toulouse.models import Category
from agenda_toulouse.web import PoliteClient

pytestmark = pytest.mark.unit

URL = "https://www.fondation-bemberg.fr/agenda/les-incontournables-1h"


def make_card(kind: str = "Visite guidée", url: str = f"{URL}?datetime=1799240400") -> str:
    return f"""
    <div class="card-body">
      <div class="subtitle">{kind}</div>
      <h3><a href="{url}">Les Incontournables (1h)</a></h3>
    </div>"""


def client_for(*pages: str) -> PoliteClient:
    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        number = int(request.url.params["page"])
        return httpx.Response(200, text=pages[number] if number < len(pages) else "")

    return PoliteClient(delay=0, transport=httpx.MockTransport(answer))


def test_a_visit() -> None:
    [event] = read_agenda(make_card())
    assert event.title == "Les Incontournables (1h)"
    assert event.starts_at.isoformat() == "2027-01-06T14:00:00+01:00"
    assert str(event.url) == f"{URL}?datetime=1799240400"


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        ("Visites flash", Category.VISIT),
        ("Activité", Category.WORKSHOP),
        ("Événement", Category.OTHER),
    ],
)
def test_category(kind: str, expected: Category) -> None:
    [event] = read_agenda(make_card(kind))
    assert event.category == expected


def test_a_card_without_a_date_is_ignored() -> None:
    assert read_agenda(make_card(url=URL)) == []


def test_pages_are_read_until_an_empty_one() -> None:
    with client_for(make_card(), make_card() + make_card()) as client:
        assert len(collect(client)) == 3


def test_a_changed_site_is_a_failure() -> None:
    with client_for() as client, pytest.raises(ValueError, match="No event"):
        collect(client)
