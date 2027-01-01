"""Unit tests for the posters of the films."""

from datetime import date
from pathlib import Path
from typing import Any

import httpx
import pytest

from agenda_toulouse.posters import Film, choose, download_posters, list_forms

pytestmark = pytest.mark.unit

TODAY = date(2027, 1, 15)


def make_film(**changes: object) -> dict[str, Any]:
    return {
        "id": 1,
        "title": "Le Procès",
        "original_title": "The Trial",
        "release_date": "1962-12-22",
        "popularity": 1.0,
        "poster_path": "/1.jpg",
    } | changes


@pytest.mark.parametrize("title", ["LE PROCÈS", "Le proces", "The Trial"])
def test_film_is_found_however_its_title_is_written(title: str) -> None:
    assert choose([make_film()], title, TODAY) == Film(1, "/1.jpg")


def test_other_title_is_not_enough() -> None:
    assert choose([make_film(title="Le Procès Goldman")], "Le Procès", TODAY) is None


def test_recent_film_is_preferred() -> None:
    recent = make_film(id=2, release_date="2026-12-30")
    upcoming = make_film(id=3, release_date="2027-02-01", popularity=0.5)
    film = choose([make_film(popularity=50), recent, upcoming], "Le Procès", TODAY)
    assert film is not None
    assert film.identifier == 2


@pytest.mark.parametrize(
    "films",
    [
        [],
        [make_film(), make_film(id=2, release_date="1993-01-01")],
        [make_film(poster_path=None)],
    ],
    ids=["unknown", "two old films", "no poster"],
)
def test_no_poster_rather_than_a_wrong_one(films: list[dict[str, Any]]) -> None:
    assert choose(films, "Le Procès", TODAY) is None


def test_film_without_date_is_accepted_when_alone() -> None:
    assert choose([make_film(release_date="")], "Le Procès", TODAY) is not None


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
        found = request.url.params["query"] == "Le Procès"
        return httpx.Response(200, json={"results": [make_film()] if found else []})

    with httpx.Client(transport=httpx.MockTransport(answer)) as client:
        posters = download_posters(["Le Procès", "Inconnu"], tmp_path, "key", TODAY, client)
    assert posters == {"Le Procès": "posters/1.jpg"}
    assert (tmp_path / "posters/1.jpg").read_bytes() == b"image"


def test_website_has_no_poster_when_tmdb_is_down(tmp_path: Path) -> None:
    transport = httpx.MockTransport(lambda _: httpx.Response(401))
    with httpx.Client(transport=transport) as client:
        assert download_posters(["Le Procès"], tmp_path, "key", TODAY, client) == {}
