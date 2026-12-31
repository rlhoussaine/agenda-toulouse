"""Reader for websites describing their events with the schema.org vocabulary.

The data is written for search engines, as JSON inside the page::

    <script type="application/ld+json">
      {"@graph": [{"@type": "ScreeningEvent", "name": "Paper Tiger",
                   "startDate": "2027-01-02T17:00:00+01:00", "url": "https://…",
                   "eventStatus": "https://schema.org/EventScheduled"}]}
    </script>

It is meant for robots, so it changes less often than the page itself.
"""

import html
import json
from collections.abc import Iterator

from bs4 import BeautifulSoup

from agenda_toulouse.models import Category, TimedEvent


def read_events(page: str, *, event_type: str, venue: str, category: Category) -> list[TimedEvent]:
    """Read the events of a page, except the cancelled and postponed ones.

    Args:
        page: HTML page.
        event_type: Type of the events, such as "ScreeningEvent" or "TheaterEvent".
        venue: Slug of the venue.
        category: Category of all events.

    Raises:
        ValueError: If the page has no such data, which means that it has changed.
    """
    items = list(_read_items(page))
    if not items:
        msg = "No schema.org data found on the page"
        raise ValueError(msg)
    return [
        TimedEvent.model_validate(
            {
                "venue": venue,
                "title": html.unescape(item["name"]),
                "category": category,
                "url": item["url"],
                "starts_at": item["startDate"],
            }
        )
        for item in items
        if item.get("@type") == event_type
        and not item.get("eventStatus", "").endswith(("EventCancelled", "EventPostponed"))
    ]


def _read_items(page: str) -> Iterator[dict]:
    for script in BeautifulSoup(page, "html.parser").select('script[type="application/ld+json"]'):
        content = json.loads(script.get_text())
        for item in content if isinstance(content, list) else [content]:
            yield from item.get("@graph", [item])
