"""Pictures of the events, from the websites of the venues.

A picture belongs to its author: the website only shows those of the venues that gave
their written agreement (:data:`AUTHORISED_VENUES`). A private preview can show them
all, to see what the website would look like: it must never be put online.

Most websites name the picture of a page for the social networks::

    <meta property="og:image" content="https://theatredupave.org/…/Ubu.jpg">

:data:`SELECTORS` is for the websites that do not, and :data:`LISTINGS` for those whose
pictures are next to the titles, on the page of the programme.

Pictures are copied into the website, all in the format of a film poster (see
:func:`make_poster`): visitors then send nothing to the venues.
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
from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageOps, ImageStat

from agenda_toulouse.models import Category, Event
from agenda_toulouse.web import PoliteClient, RobotsForbiddenError

logger = logging.getLogger(__name__)

# Add a venue here only once it has agreed in writing, for example "theatre-du-capitole".
AUTHORISED_VENUES: frozenset[str] = frozenset()

# The firewall of the city refuses to give its images: do not insist.
REFUSING_WEBSITES = frozenset({"metropole.toulouse.fr"})

DIRECTORY = "pictures"
SIZE = (340, 510)  # Twice the size on a phone, whose screen is precise.
POSTER_SHAPES = (0.6, 0.75)  # Width for a height of 1: almost nothing is lost in the frame.
LONGEST = 4  # A wider image, for a height of 1, is a decoration of the page.
CLOSE = 10  # Of 255: margins are not always perfectly white...
CLOSE_COLOUR = 100  # ... and those with a colour can have a pattern or a pale logo.
STRAIGHT = 0.6  # Share of the points of an edge that belong to a photo.
PLAIN = 12  # Highest standard deviation of the colours of a plain edge.
FORMATS = ("JPEG", "PNG", "WEBP", "GIF")

# The first one is for the websites of the city: museums, libraries, opera...
DEFAULT_SELECTORS = ("img[src*='//img.openagenda.com/']", "meta[property='og:image']")
SHOW = "img[src*='/data/spectacles/']"
SELECTORS = {
    # Coloured lines, 43 pixels high, separate the parts of the page.
    "cave-poesie": "figure.wp-block-image > img:not([height='43'])",
    # The picture for the social networks is a banner, with a very small poster.
    "comedie-de-la-roseraie": ".ddr-fiche2-poster img",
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
    """A page with a block for each event, which contains its title and its picture.

    The title can also be the description of an image.
    """

    block: str
    title: str
    url: str | None = None  # By default, the page to which the event links.


LISTINGS = {
    "grenier-theatre": Listing(
        url="https://www.greniertheatre.org/", block=".affiches", title="img[alt]"
    ),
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
) -> dict[Key, str]:
    """Download the pictures of the events into the website, and return their addresses.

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
        refused = event.url.host in REFUSING_WEBSITES
        if alone and not refused and not files[key].exists():
            missing[str(event.url.host)][files[key]] = event
    with ThreadPoolExecutor() as threads:
        list(threads.map(lambda website: _download_website(website, delay), missing.values()))

    pictures = {key: f"{DIRECTORY}/{file.name}" for key, file in files.items() if file.exists()}
    logger.info("%d pictures for %d events", len(pictures), len(events))
    return pictures


def _name(key: Key) -> str:
    return hashlib.sha256("\n".join(key).encode()).hexdigest()[:16] + ".webp"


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
                    address = listings[event.venue].get(_simplify(event.title))
                else:
                    page = client.get(str(event.url)).text
                    address = find_picture(page, str(event.url), event.venue)
                if address is None:
                    logger.info("No picture for %s (%s)", event.title, event.venue)
                    continue
                if picture := make_poster(client.get(address).content):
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
    """Return the address of the picture of each title (see :func:`_simplify`)."""
    pictures: dict[str, str] = {}
    for block in BeautifulSoup(page, "html.parser").select(listing.block):
        title, image = block.select_one(listing.title), block.select_one("img")
        if title and image and (address := _read_address(image, url)):
            text = str(title.get("alt") or title.get_text())
            pictures.setdefault(_simplify(text), address)
    return pictures


def _simplify(title: str) -> str:
    """Remove what changes between two pages: spaces, capitals, subtitle in brackets."""
    return "".join(title.partition(" (")[0].split()).casefold()


def _read_address(image: Tag, url: str) -> str | None:
    for attribute in ATTRIBUTES:
        address = str(image.get(attribute, ""))
        if address and not address.startswith("data:"):
            return urljoin(url, address).replace("http://", "https://", 1)
    return None


def make_poster(content: bytes) -> bytes | None:
    """Return the image in the format of a film poster, or nothing for a decoration.

    A wide image would lose its sides, and often its text. It is shown whole, and the
    rest of the poster continues its colours.
    """
    with Image.open(BytesIO(content), formats=FORMATS) as file:
        if file.width > LONGEST * file.height:
            return None
        image = _remove_margins(_remove_transparency(ImageOps.exif_transpose(file)))
    narrowest, widest = POSTER_SHAPES
    if narrowest <= image.width / image.height <= widest:
        poster = ImageOps.fit(image, SIZE)
    else:
        poster = _make_background(image)
        whole = ImageOps.contain(image, SIZE)
        left, top = (SIZE[0] - whole.width) // 2, (SIZE[1] - whole.height) // 2
        bands = {  # Edge of the image, and band of the poster that continues it.
            (0, 0, whole.width, 1): (0, 0, SIZE[0], top),
            (0, whole.height - 1, whole.width, whole.height): (0, top, *SIZE),
            (0, 0, 1, whole.height): (0, 0, left, SIZE[1]),
            (whole.width - 1, 0, whole.width, whole.height): (left, 0, *SIZE),
        }
        for edge, band in list(bands.items())[:2] if top else list(bands.items())[2:]:
            colours = ImageStat.Stat(whole.crop(edge))
            if max(colours.stddev) < PLAIN:
                poster.paste(tuple(round(colour) for colour in colours.mean), band)
        poster.paste(whole, (left, top))
    result = BytesIO()
    poster.save(result, "WEBP", quality=72)
    return result.getvalue()


def _remove_transparency(image: Image.Image) -> Image.Image:
    """Put the image on a white page, for which logos are made."""
    page = Image.new("RGBA", image.size, "white")
    page.alpha_composite(image.convert("RGBA"))
    return page.convert("RGB")


def _remove_margins(original: Image.Image) -> Image.Image:
    """Cut the plain margins around a photo. A drawing on a plain page does not change."""
    # On a small copy, the thin lines of a pattern fade into the margin.
    image = original.copy()
    image.thumbnail(SIZE)
    colour = image.getpixel((0, 0))
    page = Image.new("RGB", image.size, colour)
    limit = CLOSE if min(ImageStat.Stat(page).mean) > 255 - CLOSE else CLOSE_COLOUR
    bands = ImageChops.difference(image, page).split()
    largest = ImageChops.lighter(ImageChops.lighter(bands[0], bands[1]), bands[2])
    content = largest.point(lambda difference: 255 if difference > limit else 0)
    right, bottom = image.width - 1, image.height - 1
    corners = [(right, 0), (0, bottom), (right, bottom)]
    box = content.getbbox()
    if box is None or any(content.getpixel(corner) for corner in corners):
        return original
    # A little inside the photo: its first points are mixed with the margin.
    inside = max(1, image.width // 100)
    left, top, right, bottom = box[0] + inside, box[1] + inside, box[2] - inside, box[3] - inside
    if right <= left or bottom <= top:
        return original
    edges = [
        (left, top, right, top + 1),
        (left, bottom - 1, right, bottom),
        (left, top, left + 1, bottom),
        (right - 1, top, right, bottom),
    ]
    # The edges of a photo are straight: most of their points differ from the margin.
    is_photo = all(ImageStat.Stat(content.crop(edge)).mean[0] > 255 * STRAIGHT for edge in edges)
    has_margin = box != (0, 0, *image.size)
    if not (is_photo and has_margin):
        return original
    scale = original.width / image.width
    return original.crop((left * scale, top * scale, right * scale, bottom * scale))


def _make_background(image: Image.Image) -> Image.Image:
    """Enlarge the image until it is only a blur of its own colours."""
    small = ImageOps.fit(image, (SIZE[0] // 5, SIZE[1] // 5))
    blurred = small.filter(ImageFilter.GaussianBlur(7)).resize(SIZE)
    return ImageEnhance.Brightness(blurred).enhance(0.7)
