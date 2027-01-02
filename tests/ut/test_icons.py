"""Unit tests for the icons of the venues."""

from io import BytesIO
from pathlib import Path

import httpx
import pytest
from PIL import Image, ImageStat
from tests.ut.factories import make_venue

from agenda_toulouse import icons, web
from agenda_toulouse.icons import (
    SIZE,
    choose_venues,
    download_icons,
    find_icon,
    make_icon,
    read_initials,
)

pytestmark = pytest.mark.unit

PAGE = b'<link rel="icon" href="/icon.png">'


def make_image(colour: str = "red", size: int = 180) -> bytes:
    file = BytesIO()
    Image.new("RGB", (size, size), colour).save(file, "PNG")
    return file.getvalue()


def serve(monkeypatch: pytest.MonkeyPatch, pages: dict[str, bytes]) -> list[str]:
    """Replace the network: pages by address. Return the list of the addresses asked."""
    asked: list[str] = []

    def respond(request: httpx.Request) -> httpx.Response:
        asked.append(str(request.url))
        content = pages.get(str(request.url))
        kind = {".png": "image/png", ".svg": "image/svg+xml"}.get(
            request.url.path[-4:], "text/html"
        )
        return httpx.Response(
            404 if content is None else 200, content=content or b"", headers={"content-type": kind}
        )

    def make_client(**_: float) -> web.PoliteClient:
        return web.PoliteClient(delay=0, transport=httpx.MockTransport(respond))

    monkeypatch.setattr(icons, "PoliteClient", make_client)
    return asked


@pytest.mark.parametrize(
    ("page", "expected"),
    [
        ("", "https://salle.example/favicon.ico"),
        ('<link rel="shortcut icon" href="a.ico">', "https://salle.example/fr/a.ico"),
        (
            '<link rel="icon" href="/a.png" sizes="32x32">'
            '<link rel="apple-touch-icon" href="/b.png">',
            "https://salle.example/b.png",
        ),
        (
            '<link rel="apple-touch-icon" href="/a.png">'
            '<link rel="icon" href="/b.png" sizes="192x192">',
            "https://salle.example/b.png",
        ),
        (
            '<link rel="icon" href="/a.svg" sizes="any"><link rel="icon" href="/b.ico">'
            '<link rel="apple-touch-startup-image" href="/c.png">',
            "https://salle.example/b.ico",
        ),
    ],
    ids=["none", "relative", "phone", "largest", "unreadable"],
)
def test_largest_icon_is_found(page: str, expected: str) -> None:
    assert find_icon(page, "https://salle.example/fr/") == expected


def test_icon_has_no_white_margin() -> None:
    image = Image.new("RGB", (200, 200), "white")
    image.paste("red", (80, 80, 120, 120))
    file = BytesIO()
    image.save(file, "PNG")
    with Image.open(BytesIO(make_icon(file.getvalue()))) as icon:
        assert icon.size == SIZE
        _, highest_green, _ = ImageStat.Stat(icon.convert("RGB")).extrema
    assert highest_green[1] < 50


def test_small_icon_is_refused() -> None:
    assert make_icon(make_image(size=16)) == b""


def test_drawing_is_read() -> None:
    drawing = (
        b'<svg xmlns="http://www.w3.org/2000/svg" width="9" height="9">'
        b'<rect width="9" height="9" fill="red"/></svg>'
    )
    with Image.open(BytesIO(make_icon(drawing))) as icon:
        assert icon.size == SIZE
        red, _, blue = ImageStat.Stat(icon.convert("RGB")).mean
    assert red > 240
    assert blue < 20


@pytest.mark.parametrize(("colour", "page"), [("white", 0), ("navy", 255)])
def test_page_contrasts_with_the_logo(colour: str, page: int) -> None:
    logo = Image.new("RGBA", (200, 200))
    logo.paste(colour, (0, 80, 200, 120))
    file = BytesIO()
    logo.save(file, "PNG")
    with Image.open(BytesIO(make_icon(file.getvalue()))) as icon:
        assert icon.convert("L").getpixel((0, 0)) == pytest.approx(page, abs=5)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Théâtre Sorano", "TS"),
        ("Centre culturel des Minimes", "M"),
        ("Galerie Le Château d'Eau", "GC"),
        ("Le", "L"),
    ],
)
def test_initials(name: str, expected: str) -> None:
    assert read_initials(name) == expected


def test_public_website_has_only_the_icons_with_an_agreement(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    venues = [
        make_venue(slug="accord"),
        make_venue(slug="sans-accord"),
        make_venue(slug="mairie", website="https://metropole.toulouse.fr/agenda"),
    ]
    monkeypatch.setattr(icons, "AUTHORISED_VENUES", {"accord"})
    assert [venue.slug for venue in choose_venues(venues, private=False)] == ["accord"]
    assert [venue.slug for venue in choose_venues(venues, private=True)] == [
        "accord",
        "sans-accord",
    ]


def test_icons_are_downloaded_once(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    asked = serve(
        monkeypatch,
        {"https://salle.example/": PAGE, "https://salle.example/icon.png": make_image()},
    )
    venues = [
        make_venue(slug="salle", website="https://salle.example/"),
        make_venue(slug="annexe", website="https://salle.example/"),
        make_venue(slug="en-panne", website="https://panne.example/"),
    ]
    expected = {"salle": "venues/salle.webp", "annexe": "venues/annexe.webp"}
    assert download_icons(venues, tmp_path) == expected
    assert asked.count("https://salle.example/icon.png") == 1

    asked.clear()
    assert download_icons(venues[:1], tmp_path, delay=0) == {"salle": "venues/salle.webp"}
    assert asked == []
    assert [file.name for file in (tmp_path / "venues").iterdir()] == ["salle.webp"]


def test_logo_is_read_at_its_own_address(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    venues = [
        make_venue(slug=slug, website="https://metropole.toulouse.fr/agenda")
        for slug in ("image", "site", "en-panne", "mairie")
    ]
    monkeypatch.setattr(
        icons,
        "ADDRESSES",
        {
            "image": "https://image.example/logo.png",
            "site": "https://site.example/",
            "en-panne": "https://panne.example/logo.svg",
        },
    )
    asked = serve(
        monkeypatch,
        {
            "https://image.example/logo.png": make_image(),
            "https://site.example/": PAGE,
            "https://site.example/icon.png": make_image("blue"),
            "https://panne.example/logo.svg": b"<svg",
        },
    )
    chosen = choose_venues(venues, private=True)
    assert set(download_icons(chosen, tmp_path)) == {"image", "site"}
    assert not any("metropole.toulouse.fr" in address for address in asked)


def test_icon_of_the_maker_of_two_websites_is_ignored(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    sites = ["https://a.example/", "https://b.example/"]
    serve(
        monkeypatch,
        dict.fromkeys(sites, PAGE) | {f"{site}icon.png": make_image() for site in sites},
    )
    venues = [make_venue(slug=site[8], website=site) for site in sites]
    assert download_icons(venues, tmp_path) == {}
