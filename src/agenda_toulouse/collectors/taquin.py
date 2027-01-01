"""Le Taquin: https://www.le-taquin.fr.

The agenda is drawn by JavaScript, but its data is in a script of the home page::

    <script>window['wcs_tdata_1'] = [
      {"title": "JD ALLEN European [Jazz]", "start": "2027-01-29T21:00:00+00:00",
       "permalink": "https://www.le-taquin.fr/programmation/jd-allen/?wcs_timestamp=…"}
    ]</script>

The concert is at 9 pm in Toulouse: the time zone of ``start`` is wrong.
"""

import html
import json
import re
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import PARIS, Category, Event, TimedEvent, Venue
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "le-taquin",
        "name": "Le Taquin",
        "address": "23 rue des Amidonniers, 31000 Toulouse",
        "latitude": 43.6059,
        "longitude": 1.4279,
        "website": "https://www.le-taquin.fr",
    }
)

_AGENDA = re.compile(r"window\['wcs_tdata_\d+'\] = (?=\[)")


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the concerts of the home page."""
    return read_agenda(client.get(str(VENUE.website)).text)


def read_agenda(page: str) -> list[TimedEvent]:
    """Read the concerts.

    Raises:
        ValueError: If there is no concert, which means that the page has changed.
    """
    agenda = _AGENDA.search(page)
    concerts = json.JSONDecoder().raw_decode(page, agenda.end())[0] if agenda else []
    if not concerts:
        msg = "No concert found on the page"
        raise ValueError(msg)
    return [_read_concert(concert) for concert in concerts]


def _read_concert(concert: dict[str, Any]) -> TimedEvent:
    return TimedEvent.model_validate(
        {
            "venue": VENUE.slug,
            "title": html.unescape(concert["title"]),
            "category": Category.CONCERT,
            "url": concert["permalink"].partition("?")[0],
            "starts_at": datetime.fromisoformat(concert["start"]).replace(tzinfo=PARIS),
        }
    )


COLLECTOR = Collector(venue=VENUE, collect=collect)
