"""Unit tests for the generated website."""

import json
import re
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from tests.ut.factories import make_period_event, make_timed_event, make_venue

from agenda_toulouse.french import format_day
from agenda_toulouse.models import (
    PARIS,
    Category,
    CollectionReport,
    PeriodEvent,
    Seats,
    TimedEvent,
    Venue,
)
from agenda_toulouse.site import (
    CATEGORY_LABELS,
    SHOWN_DATES,
    TABS,
    build_site,
    group_by_day,
    group_by_show,
    list_periods,
    make_show_id,
)

pytestmark = pytest.mark.unit

VENUES = {"salle-exemple": make_venue()}


def build(
    output: Path,
    *events: TimedEvent | PeriodEvent,
    error: str | None = None,
    posters: dict[str, str] | None = None,
    picture: str | None = None,
    icons: dict[str, str] | None = None,
    private: bool = False,
    host: str = "github",
    venue: Venue = VENUES["salle-exemple"],
    accounts: bool = False,
) -> None:
    report = CollectionReport(
        venue="salle-exemple", finished_at=datetime(2027, 1, 10, 3, tzinfo=UTC), error=error
    )
    build_site(
        output,
        venues=[venue],
        events=events,
        reports=[report],
        now=datetime(2027, 1, 10, 5, 30, tzinfo=PARIS),
        posters=posters,
        pictures={("salle-exemple", "Le Cid"): picture} if picture else None,
        icons=icons,
        private=private,
        host=host,
        accounts=accounts,
    )


def test_performances_of_the_same_day_are_grouped() -> None:
    days = group_by_day(
        [
            make_timed_event(starts_at="2027-01-15T14:00:00+01:00"),
            make_timed_event(starts_at="2027-01-15T20:30:00+01:00"),
            make_timed_event(starts_at="2027-01-16T20:30:00+01:00"),
        ],
        VENUES,
    )
    assert [entry.when for entry in days[date(2027, 1, 15)]] == [["14:00", "20:30"]]
    assert list(days) == [date(2027, 1, 15), date(2027, 1, 16)]


def test_event_without_time_is_listed_on_its_day() -> None:
    day = date(2027, 1, 15)
    event = make_period_event(day, day)
    assert [entry.when for entry in group_by_day([event], VENUES)[day]] == [[]]
    assert list_periods([event], VENUES, day) == []


@pytest.mark.parametrize(
    ("today", "expected"),
    [
        (date(2027, 1, 10), "du 1er février 2027 au 3 mars 2027"),
        (date(2027, 2, 10), "jusqu'au 3 mars 2027"),
    ],
    ids=["not started", "started"],
)
def test_period_is_described(today: date, expected: str) -> None:
    event = make_period_event(date(2027, 2, 1), date(2027, 3, 3))
    (entry,) = list_periods([event], VENUES, today)
    assert entry.when == [expected]


def test_agenda_page_shows_the_event(tmp_path: Path) -> None:
    build(tmp_path, make_timed_event())
    page = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "vendredi 15 janvier 2027" in page
    assert (
        '<a class="title" href="https://example.org/spectacle" target="_blank">Le Cid</a>' in page
    )
    assert "Salle Exemple · Théâtre" in page


def test_title_cannot_inject_code(tmp_path: Path) -> None:
    build(tmp_path, make_timed_event(title="<script>alert(1)</script>"))
    assert "<script>alert" not in (tmp_path / "index.html").read_text(encoding="utf-8")


def test_empty_agenda_can_be_built(tmp_path: Path) -> None:
    build(tmp_path)
    assert (tmp_path / "index.html").exists()


@pytest.mark.parametrize(
    ("error", "expected"),
    [(None, "light ok"), ("HTTP 503", "light ko")],
    ids=["green", "red"],
)
def test_status_page_shows_the_light(tmp_path: Path, error: str | None, expected: str) -> None:
    build(tmp_path, error=error)
    assert expected in (tmp_path / "etat.html").read_text(encoding="utf-8")


def test_every_category_has_a_label() -> None:
    assert set(CATEGORY_LABELS) == set(Category)


def test_every_category_is_in_one_tab() -> None:
    assert sorted(category for tab in TABS.values() for category in tab) == sorted(Category)


@pytest.mark.parametrize(
    ("category", "tabs"),
    [
        (Category.TALK, "Librairies et bibliothèques"),
        (Category.CONCERT, "Librairies et bibliothèques|Concerts"),
    ],
)
def test_event_of_a_library_is_in_the_tab_of_the_libraries(
    tmp_path: Path, category: Category, tabs: str
) -> None:
    library = make_venue(has_books=True)
    build(tmp_path, make_timed_event(category=category), venue=library)
    for name in ("index.html", "lieux.html"):
        assert f'data-tabs="{tabs}"' in (tmp_path / name).read_text(encoding="utf-8")


def test_library_without_events_is_still_found_on_the_map(tmp_path: Path) -> None:
    build(tmp_path, venue=make_venue(has_books=True))
    page = (tmp_path / "lieux.html").read_text(encoding="utf-8")
    assert 'data-tabs="Librairies et bibliothèques"' in page


@pytest.mark.parametrize("category", Category)
def test_every_category_has_a_picture(tmp_path: Path, category: Category) -> None:
    build(tmp_path, make_timed_event(category=category))
    page = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert f'<symbol id="{category}"' in page
    assert f'<use href="#{category}"/>' in page


def test_event_with_a_picture_also_shows_its_category(tmp_path: Path) -> None:
    film = make_timed_event(title="Le Procès", category=Category.CINEMA)
    build(tmp_path, film, posters={"Le Procès": "posters/1.jpg"})
    assert '<use href="#cinema"/>' in (tmp_path / "index.html").read_text(encoding="utf-8")


def test_venue_shows_its_icon_or_its_initials(tmp_path: Path) -> None:
    build(tmp_path, make_timed_event())
    page = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert '<span class="icon" aria-hidden="true">SE</span>' in page

    build(tmp_path, make_timed_event(), icons={"salle-exemple": "venues/salle-exemple.webp"})
    page = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert '<img class="icon" src="venues/salle-exemple.webp"' in page


def test_day_is_written_in_french() -> None:
    assert format_day(date(2027, 3, 1)) == "lundi 1er mars 2027"


def test_venue_page_lists_the_venues(tmp_path: Path) -> None:
    build(tmp_path, make_timed_event(category=Category.OPERA))
    page = (tmp_path / "lieux.html").read_text(encoding="utf-8")
    assert '<li data-slug="salle-exemple" data-name="Salle Exemple" data-longitude="1.' in page
    assert 'data-tabs="Opéra et danse"' in page
    assert '<a href="#salle-exemple">' in page
    assert "1 événement à venir" in page


def test_venue_page_shows_all_the_dates_of_a_show_together(tmp_path: Path) -> None:
    show = [
        make_timed_event(title="Lohengrin", starts_at=f"2027-02-{day:02}T20:00:00+01:00")
        for day in range(1, SHOWN_DATES + 3)
    ]
    build(tmp_path, *show, make_timed_event(title="Stabat Mater"))
    page = (tmp_path / "lieux.html").read_text(encoding="utf-8")
    assert "2 événements à venir" in page
    assert page.count(">Lohengrin</a>") == 1
    assert '>lun. 1er févr.<span class="hour"><time>20:00</time></span></a>' in page
    assert page.count("<time>20:00</time>") >= len(show)
    assert "<summary>2 autres dates</summary>" in page


def test_venue_page_shows_the_icon_or_the_initials(tmp_path: Path) -> None:
    build(tmp_path)
    page = (tmp_path / "lieux.html").read_text(encoding="utf-8")
    assert '<span class="icon" aria-hidden="true">SE</span>' in page

    build(tmp_path, icons={"salle-exemple": "venues/salle-exemple.webp"})
    page = (tmp_path / "lieux.html").read_text(encoding="utf-8")
    assert '<img class="icon" src="venues/salle-exemple.webp"' in page


@pytest.mark.parametrize("name", ["index.html", "lieux.html"])
def test_seats_are_shown_next_to_the_time_with_the_date_of_reading(
    tmp_path: Path, name: str
) -> None:
    build(
        tmp_path,
        make_timed_event(seats=Seats.SOLD_OUT),
        make_timed_event(starts_at="2027-01-15T22:00:00+01:00"),
    )
    page = (tmp_path / name).read_text(encoding="utf-8")
    assert '<time>20:30</time> <span class="seats complet">Complet</span>' in page
    assert page.count('<span class="seats') == 1
    assert "relevé du dimanche 10 janvier 2027 à 04:00" in page


@pytest.mark.parametrize("name", ["index.html", "lieux.html"])
def test_unknown_seats_are_not_mentioned(tmp_path: Path, name: str) -> None:
    build(tmp_path, make_timed_event())
    page = (tmp_path / name).read_text(encoding="utf-8")
    assert "Complet" not in page
    assert "relevé du" not in page


def test_programme_follows_the_dates() -> None:
    first = make_timed_event(title="Carmen", starts_at="2027-02-01T20:00:00+01:00")
    second = make_timed_event(title="Aida", starts_at="2027-02-02T20:00:00+01:00")
    again = make_timed_event(title="Carmen", starts_at="2027-02-03T20:00:00+01:00")
    exhibition = make_period_event(date(2027, 1, 1), date(2027, 5, 1))
    events = [first, second, again, exhibition]
    days = group_by_day(events, VENUES)
    entries = [entry for day in days.values() for entry in day]
    entries += list_periods(events, VENUES, date(2027, 1, 15))
    [shows] = group_by_show(entries).values()
    assert [show[0].title for show in shows] == ["Une exposition", "Carmen", "Aida"]
    assert [entry.first_day.day for entry in shows[1]] == [1, 3]


def test_map_is_served_by_the_website(tmp_path: Path) -> None:
    build(tmp_path)
    page = (tmp_path / "lieux.html").read_text(encoding="utf-8")
    addresses = re.findall(r'<(?:script|link)[^>]* (?:src|href)="([^"]+)"', page)
    assert "map/map.js" in addresses
    assert all((tmp_path / address).is_file() for address in addresses)
    assert (tmp_path / "map" / "toulouse.pmtiles").is_file()


def test_venue_page_of_a_venue_without_events(tmp_path: Path) -> None:
    build(tmp_path)
    page = (tmp_path / "lieux.html").read_text(encoding="utf-8")
    assert "Rien d'annoncé pour le moment" in page


def test_every_page_links_to_the_legal_notice(tmp_path: Path) -> None:
    build(tmp_path)
    for page in tmp_path.glob("*.html"):
        assert '<a href="mentions-legales.html">' in page.read_text(encoding="utf-8")
    legal_notice = (tmp_path / "mentions-legales.html").read_text(encoding="utf-8")
    assert "GitHub, Inc., 88 Colin P. Kelly Jr. St." in legal_notice


@pytest.mark.parametrize("accounts", [True, False])
def test_favourites_are_sent_only_with_the_accounts(tmp_path: Path, *, accounts: bool) -> None:
    build(tmp_path, accounts=accounts)
    for name in ("index.html", "lieux.html"):
        page = (tmp_path / name).read_text(encoding="utf-8")
        assert ("/compte/favoris/" in page) is accounts
        assert ('<a href="/compte/">' in page) is accounts
    notice = (tmp_path / "mentions-legales.html").read_text(encoding="utf-8")
    assert ("supprimer votre compte" in notice) is accounts


def test_shows_are_listed_for_the_server_of_the_accounts(tmp_path: Path) -> None:
    dates = ("2027-01-15T20:30:00+01:00", "2027-01-10T20:30:00+01:00")
    build(tmp_path, *(make_timed_event(starts_at=day) for day in dates), accounts=True)
    catalogue = json.loads((tmp_path / "catalogue.json").read_text(encoding="utf-8"))
    assert catalogue["venues"] == {"salle-exemple": "Salle Exemple"}
    assert catalogue["shows"] == {
        "salle-exemple/le-cid": {
            "title": "Le Cid",
            "venue": "Salle Exemple",
            "first_day": "2027-01-10",
            "last_day": "2027-01-15",
        }
    }
    # Only a show that has started can have been seen.
    page = (tmp_path / "lieux.html").read_text(encoding="utf-8")
    assert "/compte/avis/?spectacle=salle-exemple%2Fle-cid" in page


def test_legal_notice_names_the_other_host(tmp_path: Path) -> None:
    build(tmp_path, host="vercel")
    legal_notice = (tmp_path / "mentions-legales.html").read_text(encoding="utf-8")
    assert "Vercel Inc., 440 N Barranca Avenue" in legal_notice
    assert "github-general-privacy-statement" not in legal_notice


def test_film_shows_its_poster_and_the_source_is_named(tmp_path: Path) -> None:
    film = make_timed_event(title="Le Procès", category=Category.CINEMA)
    play = make_timed_event(title="Le Procès", url="https://example.org/piece")
    build(tmp_path, film, posters={"Le Procès": "posters/1.jpg"})
    assert 'src="posters/1.jpg"' in (tmp_path / "index.html").read_text(encoding="utf-8")
    legal_notice = (tmp_path / "mentions-legales.html").read_text(encoding="utf-8")
    assert "uses the TMDB API" in legal_notice
    assert 'src="logos/tmdb.svg"' in legal_notice
    assert (tmp_path / "logos" / "tmdb.svg").is_file()

    build(tmp_path, play, posters={"Le Procès": "posters/1.jpg"})
    assert "posters/1.jpg" not in (tmp_path / "index.html").read_text(encoding="utf-8")


def test_font_is_served_by_the_website(tmp_path: Path) -> None:
    build(tmp_path)
    page = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "url(fonts/hanken-grotesk.woff2)" in page
    assert (tmp_path / "fonts" / "hanken-grotesk.woff2").read_bytes().startswith(b"wOF2")
    assert (tmp_path / "fonts" / "OFL.txt").exists()


def test_picture_is_a_poster_above_the_title(tmp_path: Path) -> None:
    build(tmp_path, make_timed_event(), picture="pictures/1.webp")
    page = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert page.index('src="pictures/1.webp"') < page.index('<a class="title"')
    assert "· Théâtre</span>" in page


@pytest.mark.parametrize("private", [True, False])
def test_private_preview_says_that_it_is_private(tmp_path: Path, *, private: bool) -> None:
    build(tmp_path, make_timed_event(), picture="pictures/1.webp", private=private)
    notice = (tmp_path / "mentions-legales.html").read_text(encoding="utf-8")
    assert ("à ne pas diffuser" in notice) is private
    assert ("avec l'accord écrit des lieux" in notice) is not private


@pytest.mark.parametrize(
    ("venue", "title", "category", "expected"),
    [
        ("salle-exemple", "L'Été à Toulouse !", Category.THEATRE, "salle-exemple/l-ete-a-toulouse"),
        (
            "salle-exemple",
            "L\u2019ÉTÉ À TOULOUSE",
            Category.THEATRE,
            "salle-exemple/l-ete-a-toulouse",
        ),
        ("salle-exemple", "Le Cid", Category.CINEMA, "film/le-cid"),
        ("salle-exemple", "七人の侍", Category.THEATRE, "salle-exemple/七人の侍"),
    ],
)
def test_show_keeps_its_identifier(
    venue: str, title: str, category: Category, expected: str
) -> None:
    assert make_show_id(venue, title, category) == expected


def test_show_and_venue_can_be_favourites(tmp_path: Path) -> None:
    build(tmp_path, make_timed_event())
    agenda = (tmp_path / "index.html").read_text(encoding="utf-8")
    venues = (tmp_path / "lieux.html").read_text(encoding="utf-8")
    assert 'data-show="salle-exemple/le-cid"' in agenda
    assert 'data-favourite="salle-exemple/le-cid"' in agenda
    assert 'data-favourite="salle-exemple/le-cid"' in venues
    assert 'data-favourite="lieu/salle-exemple"' in venues
