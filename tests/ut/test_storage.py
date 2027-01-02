"""Unit tests for the storage. The database is in memory."""

import sqlite3
from collections.abc import Generator
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from tests.ut.factories import make_period_event, make_timed_event, make_venue

from agenda_toulouse.models import CollectionReport, Event, Seats, TimedEvent
from agenda_toulouse.storage import (
    open_database,
    read_events,
    read_reports,
    read_venues,
    save_collection,
)

pytestmark = pytest.mark.unit

TODAY = date(2027, 1, 10)


@pytest.fixture
def database() -> Generator[sqlite3.Connection]:
    with open_database(Path(":memory:")) as connection:
        yield connection


def save(
    database: sqlite3.Connection, *events: Event, error: str | None = None, today: date = TODAY
) -> None:
    report = CollectionReport(
        venue="salle-exemple",
        finished_at=datetime(2027, 1, 10, 3, tzinfo=UTC),
        event_count=len(events),
        error=error,
    )
    save_collection(database, make_venue(), events, report, today)


def test_events_are_read_as_they_were_saved(database: sqlite3.Connection) -> None:
    show = make_timed_event()
    exhibition = make_period_event(date(2027, 1, 1), date(2027, 3, 1))
    save(database, show, exhibition)
    assert read_events(database, TODAY) == [exhibition, show]
    assert read_venues(database) == [make_venue()]


def test_new_collection_replaces_the_upcoming_events(database: sqlite3.Connection) -> None:
    save(database, make_timed_event(title="Annulé"), make_timed_event(title="Maintenu"))
    save(database, make_timed_event(title="Maintenu"))
    assert [event.title for event in read_events(database, TODAY)] == ["Maintenu"]


def test_past_events_are_kept(database: sqlite3.Connection) -> None:
    save(database, make_timed_event())  # on January 15
    save(database, today=date(2027, 1, 20))
    assert len(read_events(database, TODAY)) == 1
    assert read_events(database, date(2027, 1, 20)) == []


def test_past_event_still_on_the_website_is_not_saved_again(database: sqlite3.Connection) -> None:
    save(database, make_timed_event())  # on January 15
    save(database, make_timed_event(), today=date(2027, 1, 20))
    assert len(read_events(database, TODAY)) == 1


def test_failed_collection_keeps_the_events_and_the_error(database: sqlite3.Connection) -> None:
    save(database, make_timed_event())
    save(database, error="HTTP 503")
    assert len(read_events(database, TODAY)) == 1
    (report,) = read_reports(database)
    assert report.error == "HTTP 503"


def test_failed_collection_forgets_the_seats(database: sqlite3.Connection) -> None:
    save(database, make_timed_event(seats=Seats.SOLD_OUT))
    (event,) = read_events(database, TODAY)
    assert isinstance(event, TimedEvent)
    assert event.seats is Seats.SOLD_OUT
    save(database, error="HTTP 503")
    assert read_events(database, TODAY) == [make_timed_event()]


def test_older_database_is_updated(tmp_path: Path) -> None:
    path = tmp_path / "agenda.db"
    with open_database(path) as connection:
        save(connection, make_timed_event())
        connection.execute("ALTER TABLE events DROP COLUMN seats")
        connection.execute("ALTER TABLE venues DROP COLUMN has_books")
    with open_database(path) as connection:
        assert read_venues(connection) == [make_venue()]
        assert read_events(connection, TODAY) == [make_timed_event()]


def test_venue_is_updated(database: sqlite3.Connection) -> None:
    save(database)
    renamed = make_venue(name="Nouveau nom", has_books=True)
    report = CollectionReport(venue=renamed.slug, finished_at=datetime(2027, 1, 11, tzinfo=UTC))
    save_collection(database, renamed, [], report, TODAY)
    assert read_venues(database) == [renamed]
