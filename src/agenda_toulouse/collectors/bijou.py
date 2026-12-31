"""Le Bijou: https://www.le-bijou.net.

The site is made with Wix, which puts the data of the page in a JSON script::

    <script id="wix-warmup-data">
      {"appsWarmupData": {"<application>": {"<widget>": {"events": {"events": [
        {"title": "Lise Martin", "slug": "lise-martin-3",
         "scheduling": {"config": {"startDate": "2027-01-14T20:00:00.000Z"}}}
      ]}}}}}
    </script>

Only the next twenty evenings are there, which is about a month.
"""

import json
from collections.abc import Sequence
from typing import Any

from bs4 import BeautifulSoup

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import Category, Event, TimedEvent, Venue
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "le-bijou",
        "name": "Le Bijou",
        "address": "123 avenue de Muret, 31300 Toulouse",
        "latitude": 43.5844,
        "longitude": 1.4276,
        "website": "https://www.le-bijou.net",
    }
)
PROGRAMME = "https://www.le-bijou.net/programmation-lebijou"

# The site gives no category. Most evenings are concerts, others say what they are.
CATEGORY_BY_WORD = {
    "comédie club": Category.COMEDY,
    "théâtre": Category.THEATRE,
    "blind-test": Category.OTHER,
    "slam": Category.OTHER,
}


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the programme."""
    return read_programme(client.get(PROGRAMME).text)


def read_programme(page: str) -> list[TimedEvent]:
    """Read the evenings of the programme.

    Raises:
        ValueError: If there is no evening, which means that the page has changed.
    """
    # Without this script, the page has changed: the unpacking fails.
    [script] = BeautifulSoup(page, "html.parser").select("#wix-warmup-data")
    applications = json.loads(script.get_text())["appsWarmupData"]
    evenings = [
        evening
        for widgets in applications.values()
        for widget in widgets.values()
        if isinstance(widget, dict) and "events" in widget
        for evening in widget["events"]["events"]
    ]
    if not evenings:
        msg = "No evening found on the page"
        raise ValueError(msg)
    return [_read_evening(evening) for evening in evenings]


def _read_evening(evening: dict[str, Any]) -> TimedEvent:
    return TimedEvent.model_validate(
        {
            "venue": VENUE.slug,
            "title": evening["title"],
            "category": _find_category(evening["title"].lower()),
            "url": f"https://www.le-bijou.net/events/{evening['slug']}",
            "starts_at": evening["scheduling"]["config"]["startDate"],
        }
    )


def _find_category(title: str) -> Category:
    for word, category in CATEGORY_BY_WORD.items():
        if word in title:
            return category
    return Category.CONCERT


COLLECTOR = Collector(venue=VENUE, collect=collect)
