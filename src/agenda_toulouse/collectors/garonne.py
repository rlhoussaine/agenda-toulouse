"""Théâtre Garonne: https://www.theatregaronne.com.

The agenda is a single page, with one block per performance::

    <div class="seance">
      <time datetime="2027-01-09T17:00:00+01:00">…</time>
      <div class="seance-tags"><span>cirque</span><span>danse</span></div>
      <div class="seance-title"><a href="/spectacle/…">Frames</a></div>
      <div class="seance-lieu">galeries</div>
    </div>

The legal notice allows links to the site, but not "deep" ones (to an inner
page). Events therefore link to the home page.
"""

from collections.abc import Sequence

from bs4 import BeautifulSoup, Tag

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import Category, Event, TimedEvent, Venue
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "theatre-garonne",
        "name": "Théâtre Garonne",
        "address": "1 avenue du Château d'Eau, 31300 Toulouse",
        "latitude": 43.6027,
        "longitude": 1.4253,
        "website": "https://www.theatregaronne.com",
    }
)
AGENDA = "https://www.theatregaronne.com/agenda"

# An event has several tags ("danse / théâtre", "musique"...): the first word
# found in them, in this order, gives the category.
CATEGORY_BY_WORD = {
    "danse": Category.DANCE,
    "théâtre": Category.THEATRE,
    "marionnette": Category.THEATRE,
    "performance": Category.THEATRE,
    "concert": Category.CONCERT,
    "film": Category.CINEMA,
    "installation": Category.EXHIBITION,
    "rencontre": Category.TALK,
}


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the agenda, one event per performance."""
    return read_agenda(client.get(AGENDA).text)


def read_agenda(page: str) -> list[TimedEvent]:
    """Read the performances given at the theatre and open to everyone.

    Raises:
        ValueError: If there is no performance, which means that the page has changed.
    """
    performances = BeautifulSoup(page, "html.parser").select(".seance")
    if not performances:
        msg = "No performance found on the page"
        raise ValueError(msg)
    return [
        _read_performance(block)
        for block in performances
        if _is_on_site(block) and "représentation scolaire" not in _read_tags(block)
    ]


def _is_on_site(block: Tag) -> bool:
    """Tell whether the performance is given at the theatre, not in another place.

    The field also contains the guests of a talk ("avec Aurélien Bory").
    """
    [place] = block.select(".seance-lieu")
    text = place.get_text(strip=True)
    return text in {"", "galeries"} or text.startswith("avec ")


def _read_tags(block: Tag) -> str:
    return " ".join(tag.get_text(strip=True).lower() for tag in block.select(".seance-tags span"))


def _read_performance(block: Tag) -> TimedEvent:
    # Without one of these elements, the page has changed: the unpacking fails.
    [time] = block.select("time")
    [title] = block.select(".seance-title")
    return TimedEvent.model_validate(
        {
            "venue": VENUE.slug,
            "title": title.get_text(strip=True),
            "category": _find_category(_read_tags(block)),
            "url": VENUE.website,
            "starts_at": time["datetime"],
        }
    )


def _find_category(tags: str) -> Category:
    for word, category in CATEGORY_BY_WORD.items():
        if word in tags:
            return category
    return Category.OTHER


COLLECTOR = Collector(venue=VENUE, collect=collect)
