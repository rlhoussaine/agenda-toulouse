"""Reader for musicians who organise concerts in several places of Toulouse.

Their concerts are missing from the agendas of these places, so each place adds
them to its own events with :func:`add_visitors`.

* Orchestre de Chambre de Toulouse: one page, with a block per programme::

    <li class="laDate"><a href="https://…/concert/la-follia-2-2/">
      <h2>La Follia</h2>
      <div class="lesDates">
        <div><p>lundi 8 et mardi 9 février 2027</p>
             <p>20h30 • Auditorium St-Pierre-des-Cuisines, Toulouse</p></div>
      </div></a></li>

* Les Clefs de Saint-Pierre: one page per concert, whose headings are the title,
  then "Lundi 22 février 2027 à 20h00", then the place.
* Toulouse Guitare: one page, with a box of free text per concert, such as
  "Lau Noah Vendredi 21/05/ 2027 . 20h00 Salle du Sénéchal 17 Rue Rémusat…".
"""

import re
from collections.abc import Iterable, Iterator, Sequence
from datetime import datetime, time
from typing import NamedTuple

from bs4 import BeautifulSoup, Tag

from agenda_toulouse.french import DAYS, read_days
from agenda_toulouse.models import PARIS, Category, Event, TimedEvent
from agenda_toulouse.web import PoliteClient

CHAMBER_ORCHESTRA = "https://www.orchestredechambredetoulouse.fr/concerts/"
CLEFS = "https://lesclefsdesaintpierre.org/programmation/"
TOULOUSE_GUITARE = "https://www.toulouseguitare.fr/page/155127-concerts"

_HOUR = re.compile(r"\b(\d{1,2})h(\d{2})")
_GUITAR_CONCERT = re.compile(
    rf"(?P<title>.+?) (?:{'|'.join(DAYS)}) (?P<day>\d+)/(?P<month>\d+)/ ?(?P<year>\d{{4}})"
    r"\W+(?P<hour>\d+)h(?P<minute>\d\d) (?P<place>.+)",
    re.IGNORECASE,
)


class Concert(NamedTuple):
    """One performance, in any place."""

    title: str
    starts_at: datetime
    place: str
    url: str


def add_visitors(
    events: Iterable[Event], client: PoliteClient, *, venue: str, place: str
) -> list[Event]:
    """Add the concerts of visiting musicians to the events of a venue.

    Args:
        events: Events already known. A concert at the same time is the same one.
        client: HTTP client.
        venue: Slug of the venue.
        place: Word of the name of the venue, in lower case, that all of them write.
    """
    today = datetime.now(PARIS).date()
    concerts = [
        *read_chamber_orchestra(client.get(CHAMBER_ORCHESTRA).text),
        *_read_clefs(client),
        *read_toulouse_guitare(client.get(TOULOUSE_GUITARE).text),
    ]
    visitors = [
        TimedEvent.model_validate(
            {
                "venue": venue,
                "title": concert.title,
                "category": Category.CONCERT,
                "url": concert.url,
                "starts_at": concert.starts_at,
            }
        )
        for concert in concerts
        if place in concert.place.lower() and concert.starts_at.date() >= today
    ]
    return merge(events, visitors)


def merge(events: Iterable[Event], others: Iterable[Event]) -> list[Event]:
    """Add other events, except those at the same time as one already there."""
    merged = list(events)
    taken = {event.starts_at for event in merged if isinstance(event, TimedEvent)}
    for event in others:
        if isinstance(event, TimedEvent) and event.starts_at not in taken:
            taken.add(event.starts_at)
            merged.append(event)
    return merged


def read_chamber_orchestra(page: str) -> list[Concert]:
    """Read the concerts of the Orchestre de Chambre de Toulouse."""
    concerts = []
    for block in BeautifulSoup(page, "html.parser").select("li.laDate"):
        title = f"{_text(block.select('h2')[0])} – Orchestre de Chambre de Toulouse"
        url = str(block.select("a[href]")[0]["href"])
        for line in block.select(".lesDates > div"):
            days, details = (_text(paragraph) for paragraph in line.select("p")[:2])
            concerts += [
                Concert(title, start, details, url) for start in _read_starts(days, details)
            ]
    return _check(concerts, CHAMBER_ORCHESTRA)


def _read_clefs(client: PoliteClient) -> list[Concert]:
    programme = BeautifulSoup(client.get(CLEFS).text, "html.parser")
    links = dict.fromkeys(
        str(link["href"])
        for link in programme.select(f"a[href^='{CLEFS}']")
        if str(link["href"]) != CLEFS
    )
    return _check([read_clefs_concert(client.get(link).text, link) for link in links], CLEFS)


def read_clefs_concert(page: str, url: str) -> Concert:
    """Read the page of a concert of the Clefs de Saint-Pierre."""
    headings = BeautifulSoup(page, "html.parser").select("h3, h4, h5")
    title, when, place = (_text(heading) for heading in headings[:3])
    [start] = _read_starts(when, when)
    return Concert(title, start, place, url)


def read_toulouse_guitare(page: str) -> list[Concert]:
    """Read the concerts of Toulouse Guitare."""
    boxes = BeautifulSoup(page, "html.parser").select("div.box")
    return _check(
        [
            Concert(
                match["title"],
                datetime(
                    int(match["year"]),
                    int(match["month"]),
                    int(match["day"]),
                    int(match["hour"]),
                    int(match["minute"]),
                    tzinfo=PARIS,
                ),
                match["place"],
                TOULOUSE_GUITARE,
            )
            for box in boxes
            if (match := _GUITAR_CONCERT.match(_text(box)))
        ],
        TOULOUSE_GUITARE,
    )


def _read_starts(days: str, hours: str) -> Iterator[datetime]:
    """Read "lundi 8 et mardi 9 février 2027" with "14h00 & 17h00"."""
    for day in read_days(days):
        for hour, minute in _HOUR.findall(hours):
            yield datetime.combine(day, time(int(hour), int(minute)), PARIS)


def _check(concerts: Sequence[Concert], url: str) -> list[Concert]:
    if not concerts:
        msg = f"No concert found on {url}: the page has changed"
        raise ValueError(msg)
    return list(concerts)


def _text(tag: Tag) -> str:
    return " ".join(tag.get_text(" ").split())
