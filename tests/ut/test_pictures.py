"""Unit tests for the pictures of the events."""

from collections.abc import Callable
from io import BytesIO
from pathlib import Path

import httpx
import pytest
from PIL import Image
from tests.ut.factories import make_timed_event

from agenda_toulouse import pictures, web
from agenda_toulouse.models import Event
from agenda_toulouse.pictures import (
    LISTINGS,
    SIZE,
    choose_events,
    download_pictures,
    find_picture,
    read_listing,
    shrink,
)

pytestmark = pytest.mark.unit

URL = "https://theatre.example/spectacle/ubu"
PAGE = '<meta property="og:image" content="/ubu.png">'


def make_image(width: int = 1200, height: int = 800) -> bytes:
    file = BytesIO()
    Image.new("RGBA", (width, height), "red").save(file, "PNG")
    return file.getvalue()


def make_events(*titles: str) -> dict[tuple[str, str], Event]:
    events = [make_timed_event(title=title, url=f"{URL}/{title}") for title in titles]
    return choose_events(events, private=True, posters=[])


@pytest.fixture
def answer(monkeypatch: pytest.MonkeyPatch) -> Callable[[dict[str, bytes]], list[str]]:
    """Replace the network: give the pages by path, get the paths asked."""

    def install(pages: dict[str, bytes]) -> list[str]:
        asked: list[str] = []

        def respond(request: httpx.Request) -> httpx.Response:
            asked.append(request.url.path)
            content = pages.get(request.url.path)
            return httpx.Response(404 if content is None else 200, content=content or b"")

        monkeypatch.setattr(
            pictures,
            "PoliteClient",
            lambda **_: web.PoliteClient(delay=0, transport=httpx.MockTransport(respond)),
        )
        return asked

    return install


@pytest.mark.parametrize(
    ("venue", "page", "expected"),
    [
        ("theatre-du-pave", PAGE, "https://theatre.example/ubu.png"),
        (
            "mediatheque-fabre",
            '<img src="/logo.png"><img src="https://img.openagenda.com/main/1.jpg">',
            "https://img.openagenda.com/main/1.jpg",
        ),
        (
            "les-abattoirs",
            '<figure class="image-container">'
            '<img src="data:image/gif;base64,AA" data-lazy-src="http://theatre.example/expo.jpg">',
            "https://theatre.example/expo.jpg",
        ),
        ("le-rex", PAGE, None),
        ("les-abattoirs", '<figure class="image-container"><img src="data:,">', None),
    ],
    ids=["social networks", "library", "loaded later", "no picture", "no address"],
)
def test_picture_is_found_on_the_page(venue: str, page: str, expected: str | None) -> None:
    assert find_picture(page, URL, venue) == expected


def test_pictures_are_read_on_the_programme() -> None:
    page = """
        <div class="seance"><img src="/1.webp"><div class="seance-title"> Ça
            parle </div></div>
        <div class="seance"><img src="/2.webp"><div class="seance-title">Ça parle</div></div>
        <div class="seance"><div class="seance-title">Sans image</div></div>
    """
    assert read_listing(page, URL, LISTINGS["theatre-garonne"]) == {
        "Çaparle": "https://theatre.example/1.webp"
    }


@pytest.mark.parametrize("size", [(1200, 800), (800, 1200), (100, 100)])
def test_picture_is_reduced_and_not_cropped(size: tuple[int, int]) -> None:
    content = shrink(make_image(*size))
    assert content is not None
    with Image.open(BytesIO(content)) as image:
        assert image.format == "WEBP"
        assert image.width <= SIZE[0]
        assert image.height <= SIZE[1]
        assert image.width / image.height == pytest.approx(size[0] / size[1], abs=0.01)


def test_decoration_of_the_page_is_not_a_picture() -> None:
    assert shrink(make_image(1024, 43)) is None


def test_public_website_only_shows_the_venues_that_agreed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pictures, "AUTHORISED_VENUES", frozenset({"theatre-du-pave"}))
    agreed = make_timed_event(venue="theatre-du-pave")
    film = make_timed_event(venue="theatre-du-pave", title="Film", category="cinema")
    other = make_timed_event(venue="le-rex")
    events = [agreed, film, other]

    assert list(choose_events(events, private=False, posters=[]).values()) == [agreed]
    assert list(choose_events(events, private=True, posters=[]).values()) == events
    assert list(choose_events(events, private=True, posters=["Film"]).values()) == [agreed, other]


def test_nobody_has_agreed_yet() -> None:
    """When a venue agrees in writing, add it here too: this list is a legal commitment."""
    assert not pictures.AUTHORISED_VENUES


def test_pictures_are_copied_once(
    tmp_path: Path, answer: Callable[[dict[str, bytes]], list[str]]
) -> None:
    asked = answer({"/spectacle/ubu/a": PAGE.encode(), "/ubu.png": make_image()})

    found = download_pictures(make_events("a"), tmp_path)
    [picture] = found.values()
    assert (picture.width, picture.height) == (340, 227)
    assert (tmp_path / picture.address).exists()

    asked.clear()
    assert download_pictures(make_events("a"), tmp_path) == found
    assert asked == []


def test_error_does_not_stop_the_other_pictures(
    tmp_path: Path, answer: Callable[[dict[str, bytes]], list[str]]
) -> None:
    answer(
        {
            "/spectacle/ubu/empty": b"<p>Ubu</p>",
            "/spectacle/ubu/damaged": b'<meta property="og:image" content="/damaged.png">',
            "/damaged.png": b"not an image",
            "/spectacle/ubu/good": PAGE.encode(),
            "/ubu.png": make_image(),
        }
    )
    events = make_events("absent", "empty", "damaged", "good")
    assert [title for _, title in download_pictures(events, tmp_path)] == ["good"]


def test_page_about_several_events_gives_no_picture(
    tmp_path: Path, answer: Callable[[dict[str, bytes]], list[str]]
) -> None:
    asked = answer({"/spectacle/ubu": PAGE.encode(), "/ubu.png": make_image()})
    events = [make_timed_event(title=title, url=URL) for title in ("a", "b")]
    assert download_pictures(choose_events(events, private=True, posters=[]), tmp_path) == {}
    assert asked == []


def test_programme_is_read_once(
    tmp_path: Path, answer: Callable[[dict[str, bytes]], list[str]]
) -> None:
    block = '<div class="seance"><img src="/1.png"><p class="seance-title">{}</p></div>'
    page = (block.format("a") + block.format("b")).encode()
    asked = answer({"/agenda": page, "/1.png": make_image()})
    events = [
        make_timed_event(venue="theatre-garonne", title=title, url="https://www.theatregaronne.com")
        for title in ("a", "b", "c")
    ]
    found = download_pictures(choose_events(events, private=True, posters=[]), tmp_path)
    assert [title for _, title in found] == ["a", "b"]
    assert asked.count("/agenda") == 1


def test_public_website_keeps_nothing_of_the_private_preview(
    tmp_path: Path, answer: Callable[[dict[str, bytes]], list[str]]
) -> None:
    answer({"/spectacle/ubu/a": PAGE.encode(), "/ubu.png": make_image()})
    download_pictures(make_events("a"), tmp_path)
    assert list((tmp_path / "pictures").iterdir())

    assert download_pictures({}, tmp_path) == {}
    assert list((tmp_path / "pictures").iterdir()) == []
