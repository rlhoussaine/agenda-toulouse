"""Posters of the films, from TMDB (The Movie Database).

Cinemas only give a title, so the film is searched by title::

    GET https://api.themoviedb.org/3/search/movie?query=Paper Tiger&language=fr-FR
    {"results": [{"id": 1, "title": "Paper Tiger", "original_title": "Paper Tiger",
                  "release_date": "2026-11-04", "popularity": 12.5,
                  "poster_path": "/abc.jpg"}]}

A wrong poster is worse than none: without a sure match, the page keeps the
drawing of the cinema. The images are copied into the website, so that TMDB does
not see who visits it. They are downloaded again at each generation: nothing is
kept longer than needed.

TMDB is free for non-commercial use, with a key and a notice (see the legal
notice page). It does not own the posters: their rights belong to the
distributors.
"""

import logging
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import httpx

from agenda_toulouse.models import Category, Event

logger = logging.getLogger(__name__)

SEARCH = "https://api.themoviedb.org/3/search/movie"
IMAGES = "https://image.tmdb.org/t/p/w185"
DIRECTORY = "posters"

# Several films often share a title. In the cinemas that show new films, the right one
# is just out. Elsewhere (Cinémathèque, libraries) it is rather a famous one.
NEW_FILM_CINEMAS = {
    "american-cosmograph",
    "cinema-abc",
    "cinema-le-cratere",
    "utopia-borderouge",
}
RECENT = timedelta(days=730)
FAMOUS_VOTES = 500
MUCH_MORE = 10
SHORTEST_TITLE = 3


@dataclass(frozen=True)
class Film:
    """A film found on TMDB."""

    identifier: int
    poster_path: str


def download_posters(
    events: Iterable[Event], output: Path, token: str, today: date, client: httpx.Client
) -> dict[str, str]:
    """Download the posters of the films.

    When TMDB does not answer, the posters already found are kept: the website
    must be generated anyway.

    Args:
        events: Events of the agenda. Those that are not films are ignored.
        output: Directory of the website.
        token: "API read access token" of a TMDB account.
        today: Used to choose between films with the same title.
        client: HTTP client.

    Returns:
        The address of the poster in the website, for each title found.
    """
    (output / DIRECTORY).mkdir(parents=True, exist_ok=True)
    client.headers["Authorization"] = f"Bearer {token}"
    posters: dict[str, str] = {}
    films = [event for event in events if event.category == Category.CINEMA]
    titles = sorted({film.title for film in films})
    new = {film.title for film in films if film.venue in NEW_FILM_CINEMAS}
    try:
        for title in titles:
            film = find_film(title, client, released_near=today if title in new else None)
            if film is None:
                logger.info("No poster for %s", title)
                continue
            name = f"{DIRECTORY}/{film.identifier}.jpg"
            if not (output / name).exists():
                image = client.get(f"{IMAGES}{film.poster_path}")
                (output / name).write_bytes(image.raise_for_status().content)
            posters[title] = name
    except httpx.HTTPError:
        logger.exception("TMDB does not answer, the other films have no poster")
    logger.info("%d posters for %d films", len(posters), len(titles))
    return posters


def find_film(title: str, client: httpx.Client, *, released_near: date | None) -> Film | None:
    """Search a film, under every form of its title."""
    same_title: dict[int, dict[str, Any]] = {}
    for form in list_forms(title):
        answer = client.get(SEARCH, params={"query": form, "language": "fr-FR"})
        films = keep_same_title(answer.raise_for_status().json()["results"], title, form)
        same_title |= {film["id"]: film for film in films}
    return choose(list(same_title.values()), released_near=released_near)


def list_forms(title: str) -> list[str]:
    """Return the titles to search, the most complete first.

    >>> list_forms("Les Affranchis (Goodfellas)")
    ['Les Affranchis (Goodfellas)', 'Les Affranchis', 'Goodfellas']
    >>> list_forms("Perceval le Gallois – Fest Erde")
    ['Perceval le Gallois – Fest Erde', 'Perceval le Gallois']
    """
    forms = [title]
    bare = re.split(r" [–—] ", title)[0]
    forms.append(re.sub(r"\s*\([^)]*\)", "", bare).strip())
    forms.append(_read_original_title(title))
    return list(dict.fromkeys(form for form in forms if len(form) >= SHORTEST_TITLE))


def _read_original_title(title: str) -> str:
    """Read the title between brackets: "Les Affranchis (Goodfellas)"."""
    between = re.search(r"\(([^)]{3,})\)", title)
    return between[1].strip() if between else ""


def keep_same_title(results: list[dict[str, Any]], title: str, form: str) -> list[dict[str, Any]]:
    """Keep the films with a poster, a release date and exactly this title.

    When the cinema also gives the original title, it must be the same, unless TMDB
    has it in another alphabet (Japanese films...).
    """
    original = _simplify(_read_original_title(title))
    return [
        film
        for film in results
        if film["poster_path"]
        and film.get("release_date")
        and _simplify(form) in {_simplify(film["title"]), _simplify(film["original_title"])}
        and (
            not original
            or original == _simplify(film["original_title"])
            or not _simplify(film["original_title"]).isascii()
        )
    ]


def choose(films: list[dict[str, Any]], *, released_near: date | None) -> Film | None:
    """Choose between films with the same title. In case of doubt, return none of them."""
    if len(films) > 1 and released_near is not None:
        films = [film for film in films if _is_recent(film["release_date"], released_near)]
        films = _keep_first(films, "popularity", minimum=0, ratio=1.5)
    elif len(films) > 1:
        films = _keep_first(films, "vote_count", minimum=FAMOUS_VOTES, ratio=MUCH_MORE)
    if not films:
        return None
    [film] = films
    return Film(identifier=film["id"], poster_path=film["poster_path"])


def _keep_first(
    films: list[dict[str, Any]], measure: str, *, minimum: float, ratio: float
) -> list[dict[str, Any]]:
    """Keep the film far ahead of the others, if there is one."""
    ranked = sorted(films, key=lambda film: film[measure], reverse=True)
    second = ranked[1][measure] if len(ranked) > 1 else 0
    return [
        film
        for film in ranked[:1]
        if film[measure] >= minimum and (len(ranked) == 1 or film[measure] > ratio * second)
    ]


def _is_recent(release: str, today: date) -> bool:
    return abs(date.fromisoformat(release) - today) < RECENT


def _simplify(title: str) -> str:
    """Keep the letters and digits only: cinemas do not agree on the rest."""
    letters = unicodedata.normalize("NFKD", title.casefold().replace("œ", "oe"))
    return "".join(letter for letter in letters if letter.isalnum())
