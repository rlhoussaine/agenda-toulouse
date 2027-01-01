"""Le Vent des Signes: https://www.leventdessignes.fr.

The agenda is on the home page, with one block per event. The year is only in the
comment before the block, which gives the day after the event::

    <!--180001080018/01/2027-->
    <article>
      <a href="https://www.leventdessignes.fr/class/…/" class="post-link">
        <div class="event-genre">In a landscape</div>
        <div class="event-title">Concert</div>
        <div class="event-auteur">Sara Lehad, électroacoustique (Paris)</div>
        <div class="event-dates">17 jan / 19h</div>
        <div class="event-lieu">Le Vent des Signes (Toulouse)</div>
      </a>
    </article>
"""

import re
from collections.abc import Sequence
from datetime import date, datetime, time

from bs4 import BeautifulSoup, Comment, Tag

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.french import parse_date
from agenda_toulouse.models import PARIS, Category, Event, TimedEvent, Venue
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "vent-des-signes",
        "name": "Le Vent des Signes",
        "address": "6 impasse Varsovie, 31300 Toulouse",
        "latitude": 43.597,
        "longitude": 1.4294,
        "website": "https://www.leventdessignes.fr",
    }
)

CATEGORY_BY_GENRE = {
    "atelier": Category.WORKSHOP,
    "in a landscape": Category.CONCERT,
    "rencontre": Category.TALK,
}

_DAY_AFTER = re.compile(r"(\d\d)/(\d\d)/(\d{4})$")
# Residencies and shootings last several days, without a time: they do not match.
_DATE = re.compile(r"(?P<day>\d+) (?P<month>\w+) ?[/|] ?(?P<hour>\d+)h(?P<minute>\d\d)?")


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the public events given in the theatre."""
    return read_agenda(client.get(str(VENUE.website)).text, datetime.now(PARIS).date())


def read_agenda(page: str, today: date) -> list[TimedEvent]:
    """Read the events from today onwards.

    Raises:
        ValueError: If there is no block, which means that the page has changed.
    """
    blocks = BeautifulSoup(page, "html.parser").select("article:has(.event-dates)")
    if not blocks:
        msg = "No event found on the page"
        raise ValueError(msg)
    events = [event for block in blocks if (event := _read_event(block)) is not None]
    return [event for event in events if event.starts_at.date() >= today]


def _read_event(block: Tag) -> TimedEvent | None:
    """Read an event, or nothing if it is elsewhere or has no date and time."""
    texts = {
        name: " ".join(block.select(f".event-{name}")[0].get_text().split())
        for name in ("genre", "title", "auteur", "dates", "lieu")
    }
    when = _DATE.match(texts["dates"])
    day_after = _DAY_AFTER.search(str(block.find_previous(string=_is_comment)))
    if when is None or day_after is None or not texts["lieu"].startswith("Le Vent"):
        return None
    limit = date(int(day_after[3]), int(day_after[2]), int(day_after[1]))
    day = parse_date(f"{when['day']} {when['month']}. {limit.year}")
    if day > limit:  # The day after 31 December is in the next year.
        day = day.replace(year=day.year - 1)
    [link] = block.select("a.post-link")
    return TimedEvent.model_validate(
        {
            "venue": VENUE.slug,
            "title": " – ".join(filter(None, (texts["title"], texts["auteur"]))),
            "category": _find_category(texts["genre"]),
            "url": link["href"],
            "starts_at": datetime.combine(
                day, time(int(when["hour"]), int(when["minute"] or 0)), PARIS
            ),
        }
    )


def _is_comment(text: str | None) -> bool:
    return isinstance(text, Comment)


def _find_category(genre: str) -> Category:
    for name, category in CATEGORY_BY_GENRE.items():
        if genre.lower().startswith(name):
            return category
    return Category.OTHER


COLLECTOR = Collector(venue=VENUE, collect=collect)
