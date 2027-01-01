"""Pictures of the events, from the websites of the venues.

A picture belongs to its author: the website only shows those of the venues that gave
their written agreement (:data:`AUTHORISED_VENUES`). A private preview can show them
all, to see what the website would look like: it must never be put online.

Most websites name the picture of a page for the social networks::

    <meta property="og:image" content="https://theatredupave.org/…/Ubu.jpg">

:data:`SELECTORS` is for the websites that do not, and :data:`LISTINGS` for those whose
pictures are next to the titles, on the page of the programme.

Pictures are copied, in a small size, into the website: visitors then send nothing to
the venues.
"""

import hashlib
import logging
from collections import Counter, defaultdict
from collections.abc import Collection, Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup, Tag
from PIL import Image

from agenda_toulouse.models import Category, Event
from agenda_toulouse.web import PoliteClient, RobotsForbiddenError

logger = logging.getLogger(__name__)

# Add a venue here only once it has agreed in writing, for example "theatre-du-capitole".
AUTHORISED_VENUES: frozenset[str] = frozenset()

DIRECTORY = "pictures"
SIZE = (340, 510)  # Twice the size on a phone, whose screen is precise.
LONGEST = 4  # A wider image, for a height of 1, is a decoration of the page.
FORMATS = ("JPEG", "PNG", "WEBP", "GIF")

# The first one is for the websites of the city: museums, libraries, opera...
DEFAULT_SELECTORS = ("img[src*='//img.openagenda.com/']", "meta[property='og:image']")
SHOW = "img[src*='/data/spectacles/']"
SELECTORS = {
    # Coloured lines, 43 pixels high, separate the parts of the page.
    "cave-poesie": "figure.wp-block-image > img:not([height='43'])",
    "comedie-de-toulouse": SHOW,
    "le-fil-a-plomb": "img[src*='/uploads/']",
    "le-rex": SHOW,
    "le-taquin": ".wcs-single-right img",
    "les-abattoirs": "figure.image-container img",
    "theatre-du-chien-blanc": "a > img[data-src*='/uploads/']",
}

# The image is in one of these attributes: websites load it only when it is visible.
ATTRIBUTES = ("content", "data-original", "data-lazy-src", "data-src", "src")


@dataclass(frozen=True)
class Listing:
    """A page with a block for each event, which contains its title and its picture."""

    block: str
    title: str
    url: str | None = None  # By default, the page to which the event links.


LISTINGS = {
    "theatre-de-la-cite": Listing(
        url="https://theatre-cite.com/programmation/",
        block=".programmation-grid__item",
        title=".programmation-grid__item__title__inner",
    ),
    "theatre-garonne": Listing(
        url="https://www.theatregaronne.com/agenda", block=".seance", title=".seance-title"
    ),
    "theatre-du-pont-neuf": Listing(block=".full_section_inner", title="h2"),
}


@dataclass(frozen=True)
class Picture:
    """A picture copied into the website."""

    address: str
    width: int
    height: int


# An event is known by its venue and its title: its performances share the same picture.
Key = tuple[str, str]


def choose_events(
    events: Iterable[Event], *, private: bool, posters: Collection[str]
) -> dict[Key, Event]:
    """Choose the events whose picture can be shown, one for each title of a venue.

    The agreement of a cinema is not enough for a film: its poster belongs to the
    distributor.

    Args:
        events: Events of the agenda.
        private: Whether the website is a private preview, with all the pictures.
        posters: Titles of the films that already have a poster.
    """
    chosen: dict[Key, Event] = {}
    for event in events:
        film = event.category == Category.CINEMA
        if film and event.title in posters:
            continue
        if private or (event.venue in AUTHORISED_VENUES and not film):
            chosen.setdefault((event.venue, event.title), event)
    return chosen


def download_pictures(
    events: dict[Key, Event], output: Path, *, delay: float | None = None
) -> dict[Key, Picture]:
    """Download the pictures of the events into the website.

    Pictures already there are kept, and those of the other events are removed: after a
    private preview, the public website has none of its pictures.

    Args:
        events: Events that need a picture (see :func:`choose_events`).
        output: Directory of the website.
        delay: Pause between two requests, shortened in tests.
    """
    directory = output / DIRECTORY
    directory.mkdir(parents=True, exist_ok=True)
    files = {key: directory / _name(key) for key in events}
    for file in set(directory.iterdir()) - set(files.values()):
        file.unlink()

    # One website at a time would take too long. Each one is still read slowly.
    missing: dict[str, dict[Path, Event]] = defaultdict(dict)
    titles = Counter(event.url for event in events.values())
    for key, event in events.items():
        # The picture of a page about several events would be wrong for most of them.
        alone = titles[event.url] == 1 or event.venue in LISTINGS
        if alone and not files[key].exists():
            missing[str(event.url.host)][files[key]] = event
    with ThreadPoolExecutor() as threads:
        list(threads.map(lambda website: _download_website(website, delay), missing.values()))

    pictures = {key: _describe(file) for key, file in files.items() if file.exists()}
    logger.info("%d pictures for %d events", len(pictures), len(events))
    return pictures


def _name(key: Key) -> str:
    return hashlib.sha256("\n".join(key).encode()).hexdigest()[:16] + ".webp"


def _describe(file: Path) -> Picture:
    with Image.open(file) as image:
        return Picture(f"{DIRECTORY}/{file.name}", *image.size)


def _download_website(events: dict[Path, Event], delay: float | None) -> None:
    """Download the pictures of one website. An event in error stays without picture."""
    listings: dict[str, dict[str, str]] = {}
    with PoliteClient() if delay is None else PoliteClient(delay=delay) as client:
        for file, event in events.items():
            try:
                if listing := LISTINGS.get(event.venue):
                    if event.venue not in listings:
                        url = listing.url or str(event.url)
                        listings[event.venue] = read_listing(client.get(url).text, url, listing)
                    address = listings[event.venue].get(_remove_spaces(event.title))
                else:
                    page = client.get(str(event.url)).text
                    address = find_picture(page, str(event.url), event.venue)
                if address is None:
                    logger.info("No picture for %s (%s)", event.title, event.venue)
                    continue
                if picture := shrink(client.get(address).content):
                    file.write_bytes(picture)
            except (
                httpx.HTTPError,
                httpx.InvalidURL,
                RobotsForbiddenError,
                OSError,  # Not an image, or a damaged one.
                Image.DecompressionBombError,
            ) as error:
                logger.warning("No picture for %s (%s): %s", event.title, event.venue, error)


def find_picture(page: str, url: str, venue: str) -> str | None:
    """Return the address of the picture on the page of an event."""
    soup = BeautifulSoup(page, "html.parser")
    selectors = (SELECTORS[venue],) if venue in SELECTORS else DEFAULT_SELECTORS
    for selector in selectors:
        if image := soup.select_one(selector):
            return _read_address(image, url)
    return None


def read_listing(page: str, url: str, listing: Listing) -> dict[str, str]:
    """Return the address of the picture of each title, written without spaces.

    The spaces of a title depend on how the collector reads it.
    """
    pictures: dict[str, str] = {}
    for block in BeautifulSoup(page, "html.parser").select(listing.block):
        title, image = block.select_one(listing.title), block.select_one("img")
        if title and image and (address := _read_address(image, url)):
            pictures.setdefault(_remove_spaces(title.get_text()), address)
    return pictures


def _remove_spaces(title: str) -> str:
    return "".join(title.split())


def _read_address(image: Tag, url: str) -> str | None:
    for attribute in ATTRIBUTES:
        address = str(image.get(attribute, ""))
        if address and not address.startswith("data:"):
            return urljoin(url, address).replace("http://", "https://", 1)
    return None


def shrink(content: bytes) -> bytes | None:
    """Return a small copy of the image, never cropped, or nothing for a decoration."""
    with Image.open(BytesIO(content), formats=FORMATS) as image:
        if image.width > LONGEST * image.height:
            return None
        image.thumbnail(SIZE)
        result = BytesIO()
        image.convert("RGB").save(result, "WEBP", quality=72)
    return result.getvalue()
