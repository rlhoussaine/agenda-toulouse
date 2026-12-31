"""Théâtre du Pont Neuf: https://www.theatredupontneuf.fr.

The page of the season is written by hand, but always in the same way: the title
of the show, then its days and time. The year is only in the title of the page::

    <h1>SPECTACLES Saison 26-27</h1>
    <h2>Ça parle d'amour | Compagnie Vraiment Super</h2>
    <h3>jeudi 28 et vendredi 29 janvier | 20h30</h3>
    <p>En résidence du 19 au 27 janvier</p>

Other headings are not performances here: a residence, a show in another place, or
"semaine du 23 mars". They are ignored.
"""

import re
from collections.abc import Sequence
from datetime import datetime, time

from bs4 import BeautifulSoup

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.french import DAYS, read_days
from agenda_toulouse.models import PARIS, Category, Event, TimedEvent, Venue
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "theatre-du-pont-neuf",
        "name": "Théâtre du Pont Neuf",
        "address": "8 place Benoît Arzac, 31300 Toulouse",
        "latitude": 43.5970,
        "longitude": 1.4333,
        "website": "https://www.theatredupontneuf.fr",
    }
)

SEASON = re.compile(r"Saison (\d\d)-(\d\d)")
PERFORMANCES = re.compile(
    rf"(?P<days>(?:Du |Le )?(?:{'|'.join(DAYS)}) \d.*) \| (?P<hour>\d\d?)h(?P<minute>\d\d)?",
    re.IGNORECASE,
)


def collect(client: PoliteClient) -> Sequence[Event]:
    """Find the page of the season in the menu, then read it."""
    url = find_season(client.get(str(VENUE.website)).text)
    return read_season(client.get(url).text, url)


def find_season(page: str) -> str:
    """Return the address of the page of the season, which changes every year.

    Raises:
        ValueError: If the menu has no such page.
    """
    for link in BeautifulSoup(page, "html.parser").select("a[href*='/spectacles']"):
        if SEASON.search(link.get_text()):
            return str(link["href"])
    msg = "No page for the season in the menu"
    raise ValueError(msg)


def read_season(page: str, url: str) -> list[TimedEvent]:
    """Read the performances of the season.

    Raises:
        ValueError: If there is no season or no performance: the page has changed.
    """
    soup = BeautifulSoup(page, "html.parser")
    season = SEASON.search(soup.get_text())
    if season is None:
        msg = "No season on the page"
        raise ValueError(msg)
    events: list[TimedEvent] = []
    title = ""
    for heading in soup.select("h2, h3"):
        text = " ".join(heading.get_text(" ").split())
        if heading.name == "h2":
            title = text
        elif match := PERFORMANCES.fullmatch(text):
            hour = time(int(match["hour"]), int(match["minute"] or 0))
            events += [
                TimedEvent.model_validate(
                    {
                        "venue": VENUE.slug,
                        "title": title,
                        "category": Category.CONCERT if "Jazz" in title else Category.THEATRE,
                        "url": url,
                        "starts_at": datetime.combine(day, hour, PARIS),
                    }
                )
                for day in read_days(f"{match['days']} {_find_year(match['days'], season)}")
            ]
    if not events:
        msg = "No performance found on the page"
        raise ValueError(msg)
    return events


def _find_year(days: str, season: re.Match[str]) -> str:
    # The season goes from September to June.
    autumn = days.endswith(("septembre", "octobre", "novembre", "décembre"))
    return f"20{season[1] if autumn else season[2]}"


COLLECTOR = Collector(venue=VENUE, collect=collect)
