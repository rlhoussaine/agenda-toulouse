"""Théâtre du Chien Blanc: https://www.theatreduchienblanc.fr.

The programme has one block per show, with its identifier in a class. The line
breaks between the texts vary::

    <article class="elementor-post post-471172 spectacle type-spectacle">
      <p>Mon Chien Stupide</p>
      … du 7 janvier 2027 au 16 janvier 2027 …
    </article>

The blocks only link to the ticket office. The address of the page of each show
comes from the WordPress API, which is open::

    [{"id": 471172, "link": "https://www.theatreduchienblanc.fr/spectacle/…/"}]

The website does not say which days are without a performance, so each show is a
period and not a list of performances.
"""

import re
from collections.abc import Sequence
from typing import Any

from bs4 import BeautifulSoup, Tag

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.french import parse_date
from agenda_toulouse.models import Category, Event, PeriodEvent, Venue
from agenda_toulouse.web import PoliteClient

VENUE = Venue.model_validate(
    {
        "slug": "theatre-du-chien-blanc",
        "name": "Théâtre du Chien Blanc",
        "address": "26 rue du Général Compans, 31500 Toulouse",
        "latitude": 43.6082,
        "longitude": 1.4564,
        "website": "https://www.theatreduchienblanc.fr",
    }
)
PROGRAMME = "https://www.theatreduchienblanc.fr/programme-en-cours/"
SHOWS = "https://www.theatreduchienblanc.fr/wp-json/wp/v2/spectacle?per_page=100&_fields=id,link"

DATES = re.compile(r"\b(?:du|le) (\d+\w* \w+ 20\d\d)(?: au (\d+\w* \w+ 20\d\d))?")


def collect(client: PoliteClient) -> Sequence[Event]:
    """Read the programme, then the address of the page of each show."""
    return read_programme(client.get(PROGRAMME).text, client.get(SHOWS).json())


def read_programme(page: str, shows: list[dict[str, Any]]) -> list[PeriodEvent]:
    """Read the shows of the season.

    Raises:
        ValueError: If there is no show, which means that the page has changed.
    """
    links = {f"post-{show['id']}": show["link"] for show in shows}
    articles = BeautifulSoup(page, "html.parser").select("article.spectacle")
    if not articles:
        msg = "No show found in the programme"
        raise ValueError(msg)
    return [_read_show(article, links) for article in articles]


def _read_show(article: Tag, links: dict[str, str]) -> PeriodEvent:
    title, *texts = article.stripped_strings
    dates = DATES.search(" ".join(texts))
    if dates is None:
        msg = f"No dates for {title!r}"
        raise ValueError(msg)
    # A show missing from the API still has a useful link: the programme.
    url = next((links[name] for name in article["class"] if name in links), PROGRAMME)
    return PeriodEvent.model_validate(
        {
            "venue": VENUE.slug,
            "title": title,
            "category": Category.THEATRE,
            "url": url,
            "first_day": parse_date(dates[1]),
            "last_day": parse_date(dates[2] or dates[1]),
        }
    )


COLLECTOR = Collector(venue=VENUE, collect=collect)
