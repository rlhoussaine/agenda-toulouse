"""La Comédie de Toulouse: https://www.lacomediedetoulouse.com.

The programme is a single page, with one block per show and all its dates::

    <article class="progCard">
      <ul><li data-from="2027-01-07" data-label="Jeu. 7 janv., 20h30">…</li></ul>
      <h3 class="progName"><a href="https://…/celia-pelluet/">CELIA PELLUET</a></h3>
      <p class="progTitle">LES PARTICULES HESITENT AUSSI</p>
    </article>
"""

from collections.abc import Sequence
from datetime import datetime

from bs4 import BeautifulSoup, Tag

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import PARIS, Category, Event, TimedEvent, Venue
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "comedie-de-toulouse",
        "name": "La Comédie de Toulouse",
        "address": "16 rue Saint-Germier, 31000 Toulouse",
        "latitude": 43.6117,
        "longitude": 1.4411,
        "website": "https://www.lacomediedetoulouse.com",
    }
)
PROGRAMME = "https://www.lacomediedetoulouse.com/fr/programmation/"


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the programme, one event per performance."""
    return read_programme(client.get(PROGRAMME).text)


def read_programme(page: str) -> list[TimedEvent]:
    """Read the performances of all shows.

    Raises:
        ValueError: If there is no show, which means that the page has changed.
    """
    shows = BeautifulSoup(page, "html.parser").select(".progCard")
    if not shows:
        msg = "No show found on the page"
        raise ValueError(msg)
    return [event for show in shows for event in _read_show(show)]


def _read_show(show: Tag) -> list[TimedEvent]:
    # Without this element, the page has changed: the unpacking fails.
    [link] = show.select(".progName a")
    # The name is the comedian, often followed by the title of the show.
    title = " : ".join(
        text for part in show.select(".progName, .progTitle") if (text := part.get_text(strip=True))
    )
    events = []
    for performance in show.select("li[data-from]"):
        hour = str(performance["data-label"]).split(",")[-1].strip()
        starts_at = datetime.strptime(f"{performance['data-from']} {hour}", "%Y-%m-%d %Hh%M")
        events.append(
            TimedEvent.model_validate(
                {
                    "venue": VENUE.slug,
                    "title": title,
                    "category": Category.COMEDY,
                    "url": link["href"],
                    "starts_at": starts_at.replace(tzinfo=PARIS),
                }
            )
        )
    return events


COLLECTOR = Collector(venue=VENUE, collect=collect)
