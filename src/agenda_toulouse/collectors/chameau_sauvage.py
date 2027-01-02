"""Librairie-café Le Chameau Sauvage: https://librairielechameausauvage.fr.

The meetings are articles, read with the WordPress API. The date is inside a sentence::

    [
        {
            "date": "2026-10-08T12:41:53",
            "link": "https://librairielechameausauvage.fr/talk-du-curiosity-club/",
            "title": {"rendered": "Talk du Curiosity Club avec Miel Pagès"},
            "excerpt": {
                "rendered": "<p>… au Chameau sauvage …, mardi 13 octobre.</p>"
            },
        }
    ]

The bookshop also announces what it does elsewhere (theatres, libraries, festivals). So
only the articles which say "au Chameau" are kept: better to miss a meeting than to send
someone to the wrong place.
"""

import re
from collections.abc import Sequence
from datetime import date, datetime, time
from typing import Any

from bs4 import BeautifulSoup

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.french import MONTHS, parse_date
from agenda_toulouse.models import PARIS, Category, Event, PeriodEvent, TimedEvent, Venue
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "le-chameau-sauvage",
        "name": "Le Chameau Sauvage",
        "address": "43 avenue des États-Unis, 31200 Toulouse",
        "latitude": 43.6292,
        "longitude": 1.4328,
        "website": "https://librairielechameausauvage.fr",
        "has_books": True,
    }
)
# Category 15: workshops and meetings.
ARTICLES = (
    "https://librairielechameausauvage.fr/wp-json/wp/v2/posts"
    "?categories=15&per_page=20&_fields=date,link,title,excerpt"
)

_PLACE = re.compile(r"\bau chameau\b", re.IGNORECASE)
_DAY = re.compile(rf"\b(\d{{1,2}}|1er) ({'|'.join(MONTHS)})\b", re.IGNORECASE)
_HOUR = re.compile(r"\b(?:à|de) (\d{1,2}) ?h(?: ?(\d{2}))?\b")


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the last articles about meetings."""
    return read_articles(client.get(ARTICLES).json())


def read_articles(articles: list[dict[str, Any]]) -> list[Event]:
    """Read the meetings at the bookshop, past ones included.

    Raises:
        ValueError: If there is no article, which means that the website has changed.
    """
    if not articles:
        msg = "No article found about the meetings"
        raise ValueError(msg)
    return [event for article in articles if (event := _read_article(article))]


def _read_article(article: dict[str, Any]) -> Event | None:
    text = _read_text(article["excerpt"]["rendered"])
    day = _DAY.search(text)
    if day is None or not _PLACE.search(text):
        return None
    title = _read_text(article["title"]["rendered"])
    first_day = _add_year(day[0], published=datetime.fromisoformat(article["date"]).date())
    facts = {
        "venue": VENUE.slug,
        "title": title,
        "category": Category.WORKSHOP if "atelier" in title.lower() else Category.TALK,
        "url": article["link"],
    }
    if hour := _HOUR.search(text):
        start = datetime.combine(first_day, time(int(hour[1]), int(hour[2] or 0)), PARIS)
        return TimedEvent.model_validate(facts | {"starts_at": start})
    return PeriodEvent.model_validate(facts | {"first_day": first_day, "last_day": first_day})


def _add_year(day: str, *, published: date) -> date:
    """Return the first such day after the publication of the article."""
    this_year = parse_date(f"{day} {published.year}")
    return this_year if this_year >= published else parse_date(f"{day} {published.year + 1}")


def _read_text(html: str) -> str:
    return " ".join(BeautifulSoup(html, "html.parser").get_text().split())


COLLECTOR = Collector(venue=VENUE, collect=collect)
