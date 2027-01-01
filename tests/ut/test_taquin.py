"""Unit tests for Le Taquin."""

import json

import httpx
import pytest

from agenda_toulouse.collectors.taquin import collect, read_agenda
from agenda_toulouse.models import Category
from agenda_toulouse.web import PoliteClient

pytestmark = pytest.mark.unit

CONCERT = {
    "title": "Music &amp; Halle Jam [Jazz]",
    "start": "2027-01-07T21:00:00+00:00",
    "permalink": "https://www.le-taquin.fr/programmation/jam/?wcs_timestamp=1799355600",
}


def make_page(concerts: list[dict[str, str]]) -> str:
    return f"<script>window['wcs_tdata_1'] = {json.dumps(concerts)}; other = [];</script>"


def test_concert_has_the_time_of_toulouse() -> None:
    with PoliteClient(
        delay=0,
        transport=httpx.MockTransport(lambda _: httpx.Response(200, text=make_page([CONCERT]))),
    ) as client:
        [event] = collect(client)
    assert event.title == "Music & Halle Jam [Jazz]"
    assert event.category is Category.CONCERT
    assert str(event.url) == "https://www.le-taquin.fr/programmation/jam/"
    assert event.model_dump(mode="json")["starts_at"] == "2027-01-07T21:00:00+01:00"


@pytest.mark.parametrize("page", ["<p>Bonjour</p>", make_page([])])
def test_changed_page_is_a_failure(page: str) -> None:
    with pytest.raises(ValueError, match="No concert"):
        read_agenda(page)
