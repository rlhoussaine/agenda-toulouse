"""Generation of the website: four HTML files, without any server.

* ``index.html``: the agenda, day by day, with filters.
* ``lieux.html``: the map of the venues, and everything that each of them announces.
* ``etat.html``: the status page, with a green or red light per venue.
* ``mentions-legales.html``: the legal notice.
* ``fonts/``: the font, served by the website so that no one else sees the visits.
* ``logos/``: the logo of TMDB, unchanged, which its terms of use ask to show.
* ``map/``: the interactive map and its data, served by the website for the same reason.

This module prepares the data, the templates only display it.
"""

import json
import re
import unicodedata
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from importlib.resources import as_file, files
from itertools import chain
from pathlib import Path
from shutil import copytree

from jinja2 import Environment, PackageLoader, StrictUndefined

from agenda_toulouse.french import format_date, format_day, format_short_day
from agenda_toulouse.icons import read_initials
from agenda_toulouse.models import (
    Category,
    CollectionReport,
    PeriodEvent,
    Seats,
    TimedEvent,
    Venue,
)

CATEGORY_LABELS = {
    Category.THEATRE: "Théâtre",
    Category.OPERA: "Opéra",
    Category.CONCERT: "Concert",
    Category.DANCE: "Danse",
    Category.COMEDY: "Humour",
    Category.CINEMA: "Cinéma",
    Category.EXHIBITION: "Exposition",
    Category.FESTIVAL: "Festival",
    Category.TALK: "Conférence, rencontre",
    Category.WORKSHOP: "Atelier",
    Category.VISIT: "Visite",
    Category.OTHER: "Autre",
}

SEATS_LABELS = {Seats.SOLD_OUT: "Complet", Seats.FEW_LEFT: "Dernières places"}

# Events of the libraries and bookshops. A concert there is also in the tab of the concerts,
# but a meeting, a workshop or a reading is only in this one.
BOOKS_TAB = "Librairies et bibliothèques"
ONLY_IN_BOOKS_TAB = {Category.TALK, Category.WORKSHOP, Category.OTHER}

# Tabs at the top of the agenda, in this order. Few and familiar names.
TABS = {
    "Cinéma": [Category.CINEMA],
    "Théâtre et humour": [Category.THEATRE, Category.COMEDY],
    "Concerts": [Category.CONCERT],
    "Opéra et danse": [Category.OPERA, Category.DANCE],
    "Musées et visites": [
        Category.EXHIBITION,
        Category.VISIT,
        Category.WORKSHOP,
        Category.TALK,
    ],
    BOOKS_TAB: [],  # depends on the venue, not on the category
    "Festivals et autres": [Category.FESTIVAL, Category.OTHER],
}
TAB_BY_CATEGORY = {category: tab for tab, categories in TABS.items() for category in categories}

# Dates of a show that are visible at once in the programme of its venue. The others are folded.
SHOWN_DATES = 6


@dataclass
class Entry:
    """One line of the agenda. Performances of a same day are grouped."""

    title: str
    url: str
    venue: Venue
    category: Category
    first_day: date
    last_day: date
    when: list[str] = field(default_factory=list)
    poster: str | None = None
    # Seats left, by time. Unknown for the times that are missing.
    seats: dict[str, Seats] = field(default_factory=dict)

    @property
    def tabs(self) -> list[str]:
        """Tabs which show this event."""
        tab = TAB_BY_CATEGORY[self.category]
        if not self.venue.has_books:
            return [tab]
        return [BOOKS_TAB] if self.category in ONLY_IN_BOOKS_TAB else [BOOKS_TAB, tab]

    @property
    def show_id(self) -> str:
        """Identifier of the show, see :func:`make_show_id`."""
        return make_show_id(self.venue.slug, self.title, self.category)


def make_show_id(venue: str, title: str, category: Category) -> str:
    """Return an identifier that stays the same from one night to the next.

    The events are collected again every night, so their place in the database means nothing.
    The favourites of a visitor follow the show, not one of its dates: "theatre-sorano/le-cid".
    A film is the same one in every cinema: "film/le-cid".

    Accents, capitals and punctuation are ignored, because the websites often correct them.
    """
    decomposed = unicodedata.normalize("NFKD", title.lower())
    letters = "".join(letter for letter in decomposed if not unicodedata.combining(letter))
    # A title without any Latin letter is kept as it is.
    name = re.sub(r"[^a-z0-9]+", "-", letters).strip("-") or title
    return f"{'film' if category == Category.CINEMA else venue}/{name}"


@dataclass(frozen=True)
class Host:
    """The company that serves the website, named by the legal notice."""

    address: str
    privacy_url: str


HOSTS = {
    "github": Host(
        "GitHub, Inc., 88 Colin P. Kelly Jr. St., San Francisco, CA 94107, États-Unis "
        "(service GitHub Pages).",
        "https://docs.github.com/fr/site-policy/privacy-policies/github-general-privacy-statement",
    ),
    "vercel": Host(
        "Vercel Inc., 440 N Barranca Avenue #4133, Covina, CA 91723, États-Unis.",
        "https://vercel.com/legal/privacy-notice",
    ),
}


def build_site(
    output: Path,
    *,
    venues: Sequence[Venue],
    events: Sequence[TimedEvent | PeriodEvent],
    reports: Sequence[CollectionReport],
    now: datetime,
    posters: Mapping[str, str] | None = None,
    pictures: Mapping[tuple[str, str], str] | None = None,
    icons: Mapping[str, str] | None = None,
    private: bool = False,
    host: str = "github",
    accounts: bool = False,
) -> None:
    """Write the website.

    Args:
        output: Directory of the website, created if needed.
        venues: All venues, in the order of the lists.
        events: Upcoming events, in chronological order.
        reports: Last collection of each venue.
        now: Time of the generation, displayed on the pages.
        posters: Address of the poster of each film, by title.
        pictures: Address of the picture of the other events, by venue and title.
        icons: Address of the icon of each venue. The others have their initials.
        private: Whether this is a private preview, with pictures used before the
            agreement of the venues. The pages say so.
        host: Who serves the website, one of ``HOSTS``.
        accounts: Whether the server of the accounts (``server/``) answers at ``/compte/``.
    """
    venue_by_slug = {venue.slug: venue for venue in venues}
    templates = Environment(
        loader=PackageLoader("agenda_toulouse"),
        autoescape=True,  # titles come from other websites: never trust them
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    templates.filters["day"] = format_day
    templates.filters["short_day"] = format_short_day
    templates.filters["initials"] = read_initials

    common = {
        "labels": CATEGORY_LABELS,
        "seats_labels": SEATS_LABELS,
        "private": private,
        "accounts": accounts,
        "generated": f"{format_day(now.date())} à {now:%H:%M}",
    }
    days = group_by_day(events, venue_by_slug)
    periods = list_periods(events, venue_by_slug, now.date())
    lines = [*chain.from_iterable(days.values()), *periods]
    for entry in lines:
        if entry.category == Category.CINEMA:
            entry.poster = (posters or {}).get(entry.title)
        if entry.poster is None:
            entry.poster = (pictures or {}).get((entry.venue.slug, entry.title))
    programmes = group_by_show(lines)
    seats_read_at = {
        report.venue: f"{format_day(report.finished_at.date())} à {report.finished_at:%H:%M}"
        for report in sorted(reports, key=lambda report: report.finished_at)
        if any(entry.seats for show in programmes[report.venue] for entry in show)
    }
    pages = {
        "index.html": {
            "days": days,
            "periods": periods,
            # The oldest one: all the others are at least as fresh.
            "seats_read_at": next(iter(seats_read_at.values()), None),
            "venues": venues,
            "icons": icons or {},
            "tabs": TABS,
        },
        "lieux.html": {
            "rows": [(venue, programmes[venue.slug]) for venue in venues],
            "icons": icons or {},
            "tabs": TABS,
            "books_tab": BOOKS_TAB,
            "shown_dates": SHOWN_DATES,
            "seats_read_at": seats_read_at,
            "today": now.date(),
        },
        "etat.html": {
            "rows": [(venue_by_slug[report.venue], report) for report in reports],
        },
        "mentions-legales.html": {
            "has_posters": bool(posters),
            "has_pictures": bool(pictures or icons),
            "host": HOSTS[host],
        },
    }
    output.mkdir(parents=True, exist_ok=True)
    for name, content in pages.items():
        html = templates.get_template(name).render(common | content)
        (output / name).write_text(html, encoding="utf-8")
    if accounts:
        catalogue = {
            "venues": {venue.slug: venue.name for venue in venues},
            "shows": list_shows(lines),
        }
        content = json.dumps(catalogue, ensure_ascii=False)
        (output / "catalogue.json").write_text(content, encoding="utf-8")
    for folder in ("fonts", "logos", "map"):
        with as_file(files("agenda_toulouse") / folder) as source:
            copytree(source, output / folder, dirs_exist_ok=True)


def list_shows(entries: Sequence[Entry]) -> dict[str, dict[str, str]]:
    """Return what the server of the accounts must know of each show, by identifier.

    It keeps them after the last performance, when they have left the pages.
    """
    shows: dict[str, dict[str, str]] = {}
    for entry in entries:
        first, last = entry.first_day.isoformat(), entry.last_day.isoformat()
        show = shows.setdefault(
            entry.show_id,
            {
                "title": entry.title,
                "venue": "Cinéma" if entry.category == Category.CINEMA else entry.venue.name,
                "first_day": first,
                "last_day": last,
            },
        )
        show["first_day"] = min(show["first_day"], first)
        show["last_day"] = max(show["last_day"], last)
    return shows


def group_by_day(
    events: Sequence[TimedEvent | PeriodEvent], venue_by_slug: dict[str, Venue]
) -> dict[date, list[Entry]]:
    """Return the entries of each day, for the events lasting one day."""
    days: dict[date, dict[tuple[str, str], Entry]] = defaultdict(dict)
    for event in events:
        if isinstance(event, TimedEvent):
            day, time = event.starts_at.date(), [f"{event.starts_at:%H:%M}"]
        elif event.first_day == event.last_day:
            day, time = event.first_day, []
        else:
            continue
        entry = days[day].setdefault((event.venue, event.title), _entry(event, venue_by_slug))
        entry.when += time
        if isinstance(event, TimedEvent) and event.seats:
            entry.seats[f"{event.starts_at:%H:%M}"] = event.seats
    return {day: list(days[day].values()) for day in sorted(days)}


def list_periods(
    events: Sequence[TimedEvent | PeriodEvent], venue_by_slug: dict[str, Venue], today: date
) -> list[Entry]:
    """Return the events lasting several days, those ending first at the top."""
    periods = [
        event
        for event in events
        if isinstance(event, PeriodEvent) and event.first_day != event.last_day
    ]
    entries = []
    for event in sorted(periods, key=lambda event: event.last_day):
        entry = _entry(event, venue_by_slug)
        end = format_date(event.last_day)
        started = event.first_day <= today
        entry.when = [
            f"jusqu'au {end}" if started else f"du {format_date(event.first_day)} au {end}"
        ]
        entries.append(entry)
    return entries


def group_by_show(entries: Sequence[Entry]) -> dict[str, list[list[Entry]]]:
    """Return the programme of each venue: its shows, each one with all its dates.

    The shows are in the order of their next date.
    """
    programmes: dict[str, dict[str, list[Entry]]] = defaultdict(lambda: defaultdict(list))
    for entry in sorted(entries, key=lambda entry: entry.first_day):
        programmes[entry.venue.slug][entry.title].append(entry)
    shows = {venue: list(programme.values()) for venue, programme in programmes.items()}
    return defaultdict(list, shows)


def _entry(event: TimedEvent | PeriodEvent, venue_by_slug: dict[str, Venue]) -> Entry:
    if isinstance(event, TimedEvent):
        first_day = last_day = event.starts_at.date()
    else:
        first_day, last_day = event.first_day, event.last_day
    return Entry(
        title=event.title,
        url=str(event.url),
        venue=venue_by_slug[event.venue],
        category=event.category,
        first_day=first_day,
        last_day=last_day,
    )
