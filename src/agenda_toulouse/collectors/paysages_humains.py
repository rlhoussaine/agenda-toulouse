"""Librairie Paysages Humains: https://www.paysages-humains.fr.

Each meeting is an article of the blog, whose title is the date, without year::

    <item>
      <title><![CDATA[jeudi 3 décembre - 19h]]></title>
      <link>https://www.paysages-humains.fr/post/jeudi-3-décembre-19h</link>
      <pubDate>Sat, 28 Nov 2026 06:21:38 GMT</pubDate>
    </item>

The name of the meeting is at the top of the article, often followed by the book::

    <div data-hook="post-description">
      <p>Rencontre avec Cécile Cée autour de son livre</p>
      <p>« Ce que Cécile sait » (Marabout, 2024)</p>

The feed only has the last twenty articles, far more than the meetings to come.
"""

import re
from collections.abc import Sequence
from datetime import date, datetime, time
from email.utils import parsedate_to_datetime

from bs4 import BeautifulSoup

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.french import DAYS, read_days_without_year
from agenda_toulouse.models import PARIS, Category, Event, Seats, TimedEvent, Venue
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "librairie-paysages-humains",
        "name": "Librairie Paysages Humains",
        "address": "54 rue du Faubourg Bonnefoy, 31500 Toulouse",
        "latitude": 43.6194,
        "longitude": 1.4570,
        "website": "https://www.paysages-humains.fr",
        "has_books": True,
    }
)
FEED = "https://www.paysages-humains.fr/blog-feed.xml"

_DATE = re.compile(rf"(?:{'|'.join(DAYS)}) \d.* - (\d{{1,2}})h(\d{{2}})?")
# What follows the name of the meeting: the book, or how to book a seat.
_DETAILS = re.compile(r"\s+(?:autour d|à l.occasion|- sur réservation).*", re.IGNORECASE)
_WORKSHOP = re.compile(r"\b(?:atelier|arpentage)", re.IGNORECASE)


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the dates of the meetings, then the article of those to come."""
    today = datetime.now(PARIS).date()
    return [
        read_meeting(client.get(link).text, start=start, url=link)
        for link, start in read_feed(client.get(FEED).text)
        if start.date() >= today
    ]


def read_feed(feed: str) -> list[tuple[str, datetime]]:
    """Return the link and the start of each meeting.

    Raises:
        ValueError: If no article has a date, which means that the blog has changed.
    """
    # The HTML parser refuses the XML header, and would take the CDATA marks for comments.
    _, _, content = feed.partition("<channel>")
    content = content.replace("<![CDATA[", "").replace("]]>", "")
    meetings = []
    for item in BeautifulSoup(content, "html.parser").select("item"):
        title = item.select("title")[0].get_text().lower()
        # Other articles are news of the bookshop.
        if match := _DATE.match(title):
            # In HTML, <link> is an empty tag: the address is the text after it.
            link = str(item.select("link")[0].next_sibling).strip()
            published = parsedate_to_datetime(item.select("pubdate")[0].get_text()).date()
            meetings.append((link, _read_start(match, published)))
    if not meetings:
        msg = "No meeting found in the blog"
        raise ValueError(msg)
    return meetings


def _read_start(match: re.Match[str], published: date) -> datetime:
    [day] = read_days_without_year(match[0].partition(" - ")[0], published)
    return datetime.combine(day, time(int(match[1]), int(match[2] or 0)), PARIS)


def read_meeting(page: str, *, start: datetime, url: str) -> TimedEvent:
    """Read the name of a meeting on its page.

    Raises:
        ValueError: If there is no text, which means that the page has changed.
    """
    lines = [
        " ".join(line.get_text().split())
        for line in BeautifulSoup(page, "html.parser").select("[data-hook=post-description] p")
    ]
    first_line = next(filter(None, lines), None)
    if first_line is None:
        msg = f"No text found on {url}"
        raise ValueError(msg)
    return TimedEvent.model_validate(
        {
            "venue": VENUE.slug,
            "title": _DETAILS.sub("", first_line),
            "category": Category.WORKSHOP if _WORKSHOP.search(first_line) else Category.TALK,
            "url": url,
            "starts_at": start,
            "seats": Seats.SOLD_OUT if "COMPLET" in first_line else None,
        }
    )


COLLECTOR = Collector(venue=VENUE, collect=collect)
