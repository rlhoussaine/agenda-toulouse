"""Studio 55, café-théâtre: https://www.studio-55.fr.

The website is made with Wix. The programme has one block per performance, with
paragraphs for the title, the subtitle and the date, such as "02/01/27 20:30".
"""

from collections.abc import Sequence
from datetime import date, datetime

from bs4 import BeautifulSoup, Tag

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import PARIS, Category, Event, TimedEvent, Venue
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "studio-55",
        "name": "Studio 55",
        "address": "55 avenue Louis Breguet, 31400 Toulouse",
        "latitude": 43.5771,
        "longitude": 1.479,
        "website": "https://www.studio-55.fr",
    }
)
PROGRAMME = "https://www.studio-55.fr/spectacles"


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the programme, one event per performance."""
    return read_programme(client.get(PROGRAMME).text, datetime.now(PARIS).date())


def read_programme(page: str, today: date) -> list[TimedEvent]:
    """Read the performances from today onwards.

    Raises:
        ValueError: If there is no block, which means that the page has changed.
    """
    blocks = BeautifulSoup(page, "html.parser").select(".wixui-repeater__item")
    if not blocks:
        msg = "No show found on the page"
        raise ValueError(msg)
    performances = [_read_performance(block) for block in blocks]
    return [event for event in performances if event.starts_at.date() >= today]


def _read_performance(block: Tag) -> TimedEvent:
    texts = [" ".join(paragraph.get_text().split()) for paragraph in block.select("p")]
    title, *_, when = [text for text in texts if text]
    link = block.select_one("a[href^=http]")
    return TimedEvent.model_validate(
        {
            "venue": VENUE.slug,
            "title": title,
            "category": Category.THEATRE,
            "url": link["href"] if link else PROGRAMME,
            "starts_at": datetime.strptime(when, "%d/%m/%y %H:%M").replace(tzinfo=PARIS),
        }
    )


COLLECTOR = Collector(venue=VENUE, collect=collect)
