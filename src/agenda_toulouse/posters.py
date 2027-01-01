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

logger = logging.getLogger(__name__)

SEARCH = "https://api.themoviedb.org/3/search/movie"
IMAGES = "https://image.tmdb.org/t/p/w185"
DIRECTORY = "posters"

# Several films often share a title: one that is just out is then the right one.
RECENT = timedelta(days=540)


@dataclass(frozen=True)
class Film:
    """A film found on TMDB."""

    identifier: int
    poster_path: str


def download_posters(
    titles: Iterable[str], output: Path, token: str, today: date, client: httpx.Client
) -> dict[str, str]:
    """Download the posters of the films.

    When TMDB does not answer, the posters already found are kept: the website
    must be generated anyway.

    Args:
        titles: Titles given by the cinemas.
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
    titles = sorted(set(titles))
    try:
        for title in titles:
            film = find_film(title, today, client)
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


def find_film(title: str, today: date, client: httpx.Client) -> Film | None:
    """Search a film, under each form of its title."""
    for form in list_forms(title):
        answer = client.get(SEARCH, params={"query": form, "language": "fr-FR"})
        film = choose(answer.raise_for_status().json()["results"], form, today)
        if film is not None:
            return film
    return None


def list_forms(title: str) -> list[str]:
    """Return the titles to search, the most complete first.

    >>> list_forms("Les Affranchis (Goodfellas)")
    ['Les Affranchis (Goodfellas)', 'Les Affranchis', 'Goodfellas']
    >>> list_forms("Perceval le Gallois – Fest Erde")
    ['Perceval le Gallois – Fest Erde', 'Perceval le Gallois']
    """
    forms = [title]
    bare = re.split(r" [–—] ", title)[0]
    between = re.search(r"\(([^)]+)\)", bare)
    forms.append(re.sub(r"\s*\([^)]*\)", "", bare).strip())
    if between:
        forms.append(between[1].strip())
    return list(dict.fromkeys(filter(None, forms)))


def choose(results: list[dict[str, Any]], title: str, today: date) -> Film | None:
    """Choose the film with exactly this title, or none in case of doubt."""
    wanted = _simplify(title)
    films = [
        film
        for film in results
        if film["poster_path"]
        and wanted in {_simplify(film["title"]), _simplify(film["original_title"])}
    ]
    recent = [film for film in films if _is_recent(film.get("release_date"), today)]
    if recent:
        best = max(recent, key=lambda film: film["popularity"])
    elif len(films) == 1:
        [best] = films
    else:
        return None
    return Film(identifier=best["id"], poster_path=best["poster_path"])


def _is_recent(release: str | None, today: date) -> bool:
    return bool(release) and abs(date.fromisoformat(release) - today) < RECENT


def _simplify(title: str) -> str:
    """Keep the letters and digits only: cinemas do not agree on the rest."""
    letters = unicodedata.normalize("NFKD", title.casefold().replace("œ", "oe"))
    return "".join(letter for letter in letters if letter.isalnum())
