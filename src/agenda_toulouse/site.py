"""Generation of the website: four HTML files, without any server.

* ``index.html``: the agenda, day by day, with filters.
* ``lieux.html``: the map and the list of the venues.
* ``etat.html``: the status page, with a green or red light per venue.
* ``mentions-legales.html``: the legal notice.
* ``fonts/``: the font, served by the website so that no one else sees the visits.
* ``logos/``: the logo of TMDB, unchanged, which its terms of use ask to show.

This module prepares the data, the templates only display it.
"""

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from importlib.resources import as_file, files
from itertools import chain
from pathlib import Path
from shutil import copytree

from jinja2 import Environment, PackageLoader, StrictUndefined

from agenda_toulouse.french import format_date, format_day
from agenda_toulouse.models import Category, CollectionReport, PeriodEvent, TimedEvent, Venue
from agenda_toulouse.pictures import Picture
from agenda_toulouse.venue_map import draw_maps

# Above this width for a height of 1, a picture would lose too much in the frame of a poster.
WIDEST_POSTER = 0.8

CATEGORY_LABELS = {
    Category.THEATRE: "Théâtre",
    Category.OPERA: "Opéra",
    Category.CONCERT: "Concert",
    Category.DANCE: "Danse",
    Category.COMEDY: "Humour",
    Category.CINEMA: "Cinéma",
    Category.EXHIBITION: "Exposition",
    Category.FESTIVAL: "Festival",
    Category.TALK: "Conférence",
    Category.WORKSHOP: "Atelier",
    Category.VISIT: "Visite",
    Category.OTHER: "Autre",
}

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
    "Festivals et autres": [Category.FESTIVAL, Category.OTHER],
}
TAB_BY_CATEGORY = {category: tab for tab, categories in TABS.items() for category in categories}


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
    photo: Picture | None = None


def build_site(
    output: Path,
    *,
    venues: Sequence[Venue],
    events: Sequence[TimedEvent | PeriodEvent],
    reports: Sequence[CollectionReport],
    now: datetime,
    posters: Mapping[str, str] | None = None,
    pictures: Mapping[tuple[str, str], Picture] | None = None,
    private: bool = False,
) -> None:
    """Write the website.

    Args:
        output: Directory of the website, created if needed.
        venues: All venues, in the order of the lists.
        events: Upcoming events, in chronological order.
        reports: Last collection of each venue.
        now: Time of the generation, displayed on the pages.
        posters: Address of the poster of each film, by title.
        pictures: Pictures of the other events, by venue and title.
        private: Whether this is a private preview, with pictures used before the
            agreement of the venues. The pages say so.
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

    common = {
        "labels": CATEGORY_LABELS,
        "private": private,
        "generated": f"{format_day(now.date())} à {now:%H:%M}",
    }
    days = group_by_day(events, venue_by_slug)
    periods = list_periods(events, venue_by_slug, now.date())
    lines = [*chain.from_iterable(days.values()), *periods]
    for entry in lines:
        if entry.category == Category.CINEMA:
            entry.poster = (posters or {}).get(entry.title)
        picture = (pictures or {}).get((entry.venue.slug, entry.title))
        if entry.poster is None and picture is not None:
            if picture.width <= WIDEST_POSTER * picture.height:
                entry.poster = picture.address
            else:
                entry.photo = picture
    line_count = Counter(entry.venue.slug for entry in lines)
    pages = {
        "index.html": {
            "days": days,
            "periods": periods,
            "venues": venues,
            "tabs": TABS,
            "tab_by_category": TAB_BY_CATEGORY,
        },
        "lieux.html": {
            "maps": draw_maps(venues),
            "rows": [(venue, line_count[venue.slug]) for venue in venues],
        },
        "etat.html": {
            "rows": [(venue_by_slug[report.venue], report) for report in reports],
        },
        "mentions-legales.html": {"has_posters": bool(posters), "has_pictures": bool(pictures)},
    }
    output.mkdir(parents=True, exist_ok=True)
    for name, content in pages.items():
        html = templates.get_template(name).render(common | content)
        (output / name).write_text(html, encoding="utf-8")
    for folder in ("fonts", "logos"):
        with as_file(files("agenda_toulouse") / folder) as source:
            copytree(source, output / folder, dirs_exist_ok=True)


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
