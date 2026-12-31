"""Unit tests for the programme of the Bijou."""

import json

import pytest

from agenda_toulouse.collectors.bijou import read_programme
from agenda_toulouse.models import Category

pytestmark = pytest.mark.unit


def make_page(*titles: str) -> str:
    evenings = [
        {
            "title": title,
            "slug": "lise-martin-3",
            "scheduling": {"config": {"startDate": "2027-01-14T20:00:00.000Z"}},
        }
        for title in titles
    ]
    # An application also has widgets that are not agendas.
    application = {
        "language": "fr",
        "menu": {"items": []},
        "agenda": {"events": {"events": evenings}},
    }
    data = json.dumps({"appsWarmupData": {"140603ad": application}})
    return f'<script type="application/json" id="wix-warmup-data">{data}</script>'


def test_an_evening() -> None:
    [event] = read_programme(make_page("Lise Martin"))
    assert event.title == "Lise Martin"
    assert event.starts_at.isoformat() == "2027-01-14T21:00:00+01:00"
    assert str(event.url) == "https://www.le-bijou.net/events/lise-martin-3"


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Lise Martin", Category.CONCERT),
        ("Le Bijou Comédie Club", Category.COMEDY),
        ("Théâtre d'Hiver - Le repas des fauves", Category.THEATRE),
        ("Scène ouverte de Slam Poésie", Category.OTHER),
    ],
)
def test_category(title: str, expected: Category) -> None:
    [event] = read_programme(make_page(title))
    assert event.category == expected


@pytest.mark.parametrize("page", ["<p>Bonjour</p>", make_page()])
def test_a_changed_page_is_a_failure(page: str) -> None:
    with pytest.raises(ValueError):  # noqa: PT011
        read_programme(page)
