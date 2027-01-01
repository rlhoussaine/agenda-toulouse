"""Icons of the venues, shown next to their names in the agenda.

Every website has an icon, for the tabs of the browsers and the home screens of the
phones::

    <link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">

It is the logo of the venue, so it follows the same rule as the pictures of the events
(see :mod:`agenda_toulouse.pictures`): without the written agreement of the venue, only a
private preview shows it. The other venues have their initials (see :func:`read_initials`).
"""

import logging
import re
from collections import Counter, defaultdict
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup
from PIL import Image, ImageChops, ImageOps

from agenda_toulouse.models import Venue
from agenda_toulouse.pictures import AUTHORISED_VENUES, REFUSING_WEBSITES, remove_transparency
from agenda_toulouse.web import PoliteClient, RobotsForbiddenError

logger = logging.getLogger(__name__)

DIRECTORY = "venues"
SIZE = (72, 72)  # Three times the size on the page, for the screens of the phones.
SMALLEST = 32  # A smaller icon would be blurred.
FORMATS = ("PNG", "ICO", "JPEG", "WEBP", "GIF")
SMALL_WORDS = {"a", "au", "aux", "d", "de", "des", "du", "en", "et", "l", "la", "le", "les"}
COMMON_WORDS = {"centre", "culturel"}  # A dozen venues would have the same initials.

# The agenda of this church comes from the website of an orchestra.
OTHER_LOGO = frozenset({"eglise-saint-exupere"})


def choose_venues(venues: Iterable[Venue], *, private: bool) -> list[Venue]:
    """Choose the venues whose icon can be shown."""
    return [
        venue
        for venue in venues
        if (private or venue.slug in AUTHORISED_VENUES)
        and venue.slug not in OTHER_LOGO
        and venue.website.host not in REFUSING_WEBSITES
    ]


def download_icons(
    venues: Iterable[Venue], output: Path, *, delay: float | None = None
) -> dict[str, str]:
    """Download the icons into the website, and return their addresses, by venue.

    Icons already there are kept, and those of the other venues are removed.

    Args:
        venues: Venues that can have an icon (see :func:`choose_venues`).
        output: Directory of the website.
        delay: Pause between two requests, shortened in tests.
    """
    directory = output / DIRECTORY
    directory.mkdir(parents=True, exist_ok=True)
    files = {venue.slug: directory / f"{venue.slug}.webp" for venue in venues}
    for file in set(directory.iterdir()) - set(files.values()):
        file.unlink()

    # Some venues share a page, for example the libraries: it is read only once.
    missing: dict[str, list[Path]] = defaultdict(list)
    for venue in venues:
        if not files[venue.slug].exists():
            missing[str(venue.website)].append(files[venue.slug])
    with ThreadPoolExecutor() as threads:
        icons = list(threads.map(lambda url: _download_icon(url, delay), missing))
    websites = Counter(icons)
    for icon, targets in zip(icons, missing.values(), strict=True):
        # The same icon on two websites is the logo of the company that made them.
        if icon and websites[icon] == 1:
            for file in targets:
                file.write_bytes(icon)
    return {slug: f"{DIRECTORY}/{file.name}" for slug, file in files.items() if file.exists()}


def _download_icon(url: str, delay: float | None) -> bytes:
    """Return the icon of a website, or nothing: the venue then has its initials."""
    with PoliteClient() if delay is None else PoliteClient(delay=delay) as client:
        try:
            page = client.get(url)
            address = find_icon(page.text, str(page.url))
            return make_icon(client.get(address).content)
        except (
            httpx.HTTPError,
            httpx.InvalidURL,
            RobotsForbiddenError,
            OSError,  # Not an image that Pillow can read, for example a SVG drawing.
            Image.DecompressionBombError,
        ) as error:
            logger.warning("No icon for %s: %s", url, error)
            return b""


def find_icon(page: str, url: str) -> str:
    """Return the address of the largest icon of a website."""
    icons: dict[int, str] = {}
    for link in BeautifulSoup(page, "html.parser").select("link[rel~='icon'], link[rel^='apple']"):
        address = str(link.get("href", ""))
        rel = " ".join(link.get_attribute_list("rel"))
        if not address or address.startswith("data:") or ".svg" in address or "startup" in rel:
            continue
        # The icon for the phones measures 180 pixels, even when the page does not say it.
        usual = 180 if "apple" in rel else 16
        size = re.match(r"\d+", str(link.get("sizes", "")))
        icons.setdefault(int(size[0]) if size else usual, address)
    address = icons[max(icons)] if icons else "/favicon.ico"
    return urljoin(url, address).replace("http://", "https://", 1)


def make_icon(content: bytes) -> bytes:
    """Return the icon as a small square, or nothing if it is too small."""
    with Image.open(BytesIO(content), formats=FORMATS) as file:
        if min(file.size) < SMALLEST:
            return b""
        image = remove_transparency(file)
    # Without white margins, the logo is larger.
    drawing = ImageChops.difference(image, Image.new("RGB", image.size, "white")).getbbox()
    image = ImageOps.pad(image.crop(drawing), SIZE, color="white")
    result = BytesIO()
    image.save(result, "WEBP", quality=85)
    return result.getvalue()


def read_initials(name: str) -> str:
    """Return the two initials of a venue.

    >>> read_initials("Théâtre de la Cité")
    'TC'
    >>> read_initials("L'Écluse")
    'É'
    """
    words = re.findall(r"\w+", name)
    words = [word for word in words if word.casefold() not in SMALL_WORDS | COMMON_WORDS] or words
    return "".join(word[0].upper() for word in words[:2])
