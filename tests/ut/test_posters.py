"""Unit tests for the posters of the films."""

from datetime import date
from pathlib import Path
from typing import Any

import httpx
import pytest
from tests.ut.factories import make_timed_event

from agenda_toulouse.models import Event
from agenda_toulouse.posters import (
    Film,
    choose,
    download_posters,
    keep_same_title,
    list_forms,
)

pytestmark = pytest.mark.unit

TODAY = date(2027, 1, 15)


def make_film(**changes: object) -> dict[str, Any]:
    return {
        "id": 1,
        "title": "Le Procès",
        "original_title": "The Trial",
        "release_date": "1962-12-22",
        "popularity": 1.0,
        "vote_count": 600,
        "poster_path": "/1.jpg",
    } | changes


def make_screening(title: str, venue: str = "cinema-abc") -> Event:
    return make_timed_event(title=title, venue=venue, category="cinema")


@pytest.mark.parametrize("title", ["LE PROCÈS", "Le proces", "The Trial", "Le Procès (The Trial)"])
def test_film_is_found_however_its_title_is_written(title: str) -> None:
    form = list_forms(title)[-1]
    assert keep_same_title([make_film()], title, form) == [make_film()]


@pytest.mark.parametrize(
    "film",
    [
        make_film(title="Le Procès Goldman"),
        make_film(poster_path=None),
        make_film(release_date=""),
        make_film(original_title="Le Procès"),
    ],
    ids=["other title", "no poster", "no date", "other original title"],
)
def test_film_is_rejected(film: dict[str, Any]) -> None:
    assert keep_same_title([film], "Le Procès (The Trial)", "Le Procès") == []


def test_original_title_in_another_alphabet_is_accepted() -> None:
    film = make_film(title="La Beauté du geste", original_title="ケイコ 目を澄ませて")
    title = "La Beauté du geste (Keiko, me wo sumasete)"
    assert keep_same_title([film], title, "La Beauté du geste") == [film]


OLD, NEW = make_film(), make_film(id=2, release_date="2026-12-30", vote_count=7, popularity=1.4)


@pytest.mark.parametrize(
    ("films", "released_near", "expected"),
    [
        ([], TODAY, None),
        ([OLD], TODAY, 1),
        ([OLD, NEW], TODAY, 2),
        ([OLD, NEW], None, 1),
        ([NEW, NEW | {"id": 3}], TODAY, None),
        ([OLD, OLD | {"id": 3}], TODAY, None),
        ([OLD, OLD | {"id": 3, "vote_count": 100}], None, None),
        ([NEW, NEW | {"id": 3, "vote_count": 0}], None, None),
    ],
    ids=[
        "unknown",
        "alone",
        "new film in a cinema",
        "famous film at the Cinémathèque",
        "two new films",
        "two old films in a cinema",
        "two famous films",
        "two unknown films",
    ],
)
def test_no_poster_rather_than_a_wrong_one(
    films: list[dict[str, Any]], released_near: date | None, expected: int | None
) -> None:
    film = choose(films, released_near=released_near)
    assert (film and film.identifier) == expected


def test_forms_of_a_title() -> None:
    assert list_forms("Le Traître (Il traditore) – Procès de Palerme") == [
        "Le Traître (Il traditore) – Procès de Palerme",
        "Le Traître",
        "Il traditore",
    ]
    assert list_forms("Tomboy") == ["Tomboy"]


def test_posters_are_copied_into_the_website(tmp_path: Path) -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer key"
        if request.url.host == "image.tmdb.org":
            return httpx.Response(200, content=b"image")
        return httpx.Response(200, json={"results": [OLD, NEW]})

    events = [make_screening("Le Procès"), make_screening("Inconnu"), make_timed_event()]
    with httpx.Client(transport=httpx.MockTransport(answer)) as client:
        posters = download_posters(events, tmp_path, "key", TODAY, client)
    assert posters == {"Le Procès": "posters/2.jpg"}
    assert (tmp_path / "posters/2.jpg").read_bytes() == b"image"


def test_website_has_no_poster_when_tmdb_is_down(tmp_path: Path) -> None:
    transport = httpx.MockTransport(lambda _: httpx.Response(401))
    with httpx.Client(transport=transport) as client:
        found = download_posters([make_screening("Le Procès")], tmp_path, "key", TODAY, client)
    assert found == {}


def test_film_object() -> None:
    assert choose([OLD], released_near=None) == Film(1, "/1.jpg")
