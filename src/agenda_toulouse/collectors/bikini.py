r"""Le Bikini: https://lebikini.com.

The hall is in Ramonville, next to Toulouse. Its site is made with Next.js,
which sends the data of the page as pieces of text, to be joined together::

    <script>self.__next_f.push([1, "…\"events\":[{\"title\":\"JERSEY\",…"])</script>

Once joined, the list of events is ordinary JSON::

    {
        "title": "JERSEY",
        "slug": {"current": "jersey"},
        "status": "",
        "date": "2027-01-09T18:30:00.000Z",
        "style": "Electro",
        "eventTypes": [{"name": "Concert"}],
        "place": {"name": "Le Bikini", "bikini": true},
    }
"""

import json
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from bs4 import BeautifulSoup

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import PARIS, Category, Event, Seats, TimedEvent, Venue
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "le-bikini",
        "name": "Le Bikini",
        "address": "Rue Théodore Monod, 31520 Ramonville-Saint-Agne",
        "latitude": 43.5480,
        "longitude": 1.4835,
        "website": "https://lebikini.com",
    }
)
PROGRAMME = "https://lebikini.com/programmation"

CATEGORY_BY_TYPE = {
    "Concert": Category.CONCERT,
    "Club": Category.CONCERT,
    "Humour": Category.COMEDY,
    "Festival": Category.FESTIVAL,
}
SEATS_BY_STATUS = {"full": Seats.SOLD_OUT, "almost": Seats.FEW_LEFT}
SCRIPT_START = "self.__next_f.push("
LIST_START = '"events":'


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the programme."""
    return read_programme(client.get(PROGRAMME).text)


def read_programme(page: str) -> list[TimedEvent]:
    """Read the events given at the Bikini.

    Raises:
        ValueError: If there is no list of events, which means that the page has changed.
    """
    data = _join_data(page)
    start = data.find(LIST_START)
    if start == -1:
        msg = "No list of events found on the page"
        raise ValueError(msg)
    events, _ = json.JSONDecoder().raw_decode(data, start + len(LIST_START))
    return [_read_event(event) for event in events if _is_kept(event)]


def _join_data(page: str) -> str:
    scripts = [script.get_text() for script in BeautifulSoup(page, "html.parser").select("script")]
    pieces = [
        json.loads(script.removeprefix(SCRIPT_START).removesuffix(")"))
        for script in scripts
        if script.startswith(SCRIPT_START)
    ]
    # A piece is [1, "text"]. The few others have no text.
    return "".join(text for _, *rest in pieces for text in rest if isinstance(text, str))


def _is_kept(event: dict[str, Any]) -> bool:
    """Leave out other halls, postponed or cancelled concerts and the shuttle bus."""
    return (
        (event["place"] or {}).get("bikini") is True
        and event["status"] not in {"postponed", "cancelled", "canceled"}
        and not (event["style"] or "").startswith("Navette")
    )


def _read_event(event: dict[str, Any]) -> TimedEvent:
    starts_at = datetime.fromisoformat(event["date"]).astimezone(PARIS)
    types = [kind["name"] for kind in event["eventTypes"] or []]
    return TimedEvent.model_validate(
        {
            "venue": VENUE.slug,
            "title": event["title"],
            "category": next(
                (CATEGORY_BY_TYPE[name] for name in types if name in CATEGORY_BY_TYPE),
                Category.OTHER,
            ),
            "url": f"https://lebikini.com/{starts_at:%Y/%m/%d}/{event['slug']['current']}",
            "starts_at": starts_at,
            "seats": SEATS_BY_STATUS.get(event["status"]),
        }
    )


COLLECTOR = Collector(venue=VENUE, collect=collect)
