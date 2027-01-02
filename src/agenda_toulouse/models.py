"""Data models shared by every collector.

A collector reads the website of one venue and returns a list of events, always
in one of the two shapes below:

* :class:`TimedEvent`: one performance, at a precise time (play, concert...).
  A show performed three times gives three ``TimedEvent``.
* :class:`PeriodEvent`: something open over several days (exhibition,
  festival), or a performance whose time is not published.

Only facts are stored (title, dates, venue, link): no description, no image.
"""

import re
from datetime import date, datetime
from enum import StrEnum
from typing import Annotated, Self
from zoneinfo import ZoneInfo

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    NonNegativeInt,
    model_validator,
)

PARIS = ZoneInfo("Europe/Paris")


def _to_paris_time(value: datetime) -> datetime:
    return value.astimezone(PARIS)


# A datetime without time zone is rejected; any other is converted to local time.
ParisDatetime = Annotated[AwareDatetime, AfterValidator(_to_paris_time)]

# Short identifier used in URLs and as a key: "theatre-sorano".
Slug = Annotated[str, Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")]

NonEmptyStr = Annotated[str, Field(min_length=1)]


def _remove_control_characters(text: str) -> str:
    return re.sub(r"[\x00-\x08\x0e-\x1f\x7f]", "", text).strip()


# Some websites leave invisible characters in their titles.
Title = Annotated[NonEmptyStr, AfterValidator(_remove_control_characters)]


class Category(StrEnum):
    """Kind of event. It belongs to the event: a theatre also hosts concerts."""

    THEATRE = "theatre"
    OPERA = "opera"
    CONCERT = "concert"
    DANCE = "danse"
    COMEDY = "humour"
    CINEMA = "cinema"
    EXHIBITION = "exposition"
    FESTIVAL = "festival"
    TALK = "conference"
    WORKSHOP = "atelier"
    VISIT = "visite"
    OTHER = "autre"


class Seats(StrEnum):
    """What a venue says of the seats left, when it says something.

    No number: the agenda is read once a night, it would soon be wrong.
    """

    SOLD_OUT = "complet"
    FEW_LEFT = "dernieres-places"


class _Model(BaseModel):
    """Common settings: read-only objects, unknown fields rejected."""

    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)


class Venue(_Model):
    """A place that hosts events.

    The coordinates (used by the map) must fall around Toulouse, which catches
    a swapped latitude and longitude.
    """

    slug: Slug
    name: NonEmptyStr
    address: NonEmptyStr
    latitude: Annotated[float, Field(ge=43.4, le=43.8)]
    longitude: Annotated[float, Field(ge=1.2, le=1.7)]
    website: HttpUrl
    # A library or a bookshop: its events also have their own tab.
    has_books: bool = False


class Event(_Model):
    """What all events have in common. Collectors return one of its subclasses."""

    venue: Slug
    title: Title
    category: Category
    url: HttpUrl


class TimedEvent(Event):
    """One performance, at a precise time."""

    starts_at: ParisDatetime
    # None when the venue says nothing, which does not mean that there are seats left.
    seats: Seats | None = None


class PeriodEvent(Event):
    """An event known by its days only. Both days are included."""

    first_day: date
    last_day: date

    @model_validator(mode="after")
    def _check_day_order(self) -> Self:
        if self.last_day < self.first_day:
            msg = f"last_day ({self.last_day}) is before first_day ({self.first_day})"
            raise ValueError(msg)
        return self


class CollectionReport(_Model):
    """Outcome of one collection, shown on the site status page."""

    venue: Slug
    finished_at: ParisDatetime
    event_count: NonNegativeInt = 0
    error: NonEmptyStr | None = None

    @property
    def succeeded(self) -> bool:
        """Whether the venue gets a green light."""
        return self.error is None
