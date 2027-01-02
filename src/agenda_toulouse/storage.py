"""Storage of the agenda in a SQLite database.

Three tables: the venues, the events (one row per performance or per period)
and the last collection of each venue, for the status page.
"""

import sqlite3
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import TypedDict

from agenda_toulouse.models import CollectionReport, Event, PeriodEvent, TimedEvent, Venue

SCHEMA = """
CREATE TABLE IF NOT EXISTS venues (
    slug TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    address TEXT NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    website TEXT NOT NULL,
    has_books INTEGER NOT NULL DEFAULT 0  -- 1 for a library or a bookshop
);
CREATE TABLE IF NOT EXISTS events (
    venue TEXT NOT NULL REFERENCES venues (slug),
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    url TEXT NOT NULL,
    starts_at TEXT,           -- only for a performance at a known time
    first_day TEXT NOT NULL,  -- for a performance, first_day = last_day
    last_day TEXT NOT NULL,
    seats TEXT                -- "complet", "dernieres-places" or unknown
);
CREATE INDEX IF NOT EXISTS events_by_day ON events (last_day);
CREATE TABLE IF NOT EXISTS reports (
    venue TEXT PRIMARY KEY REFERENCES venues (slug),
    finished_at TEXT NOT NULL,
    event_count INTEGER NOT NULL,
    error TEXT
);
"""


class EventRow(TypedDict):
    """A row of the table of events."""

    venue: str
    title: str
    category: str
    url: str
    starts_at: str | None
    first_day: str
    last_day: str
    seats: str | None


@contextmanager
def open_database(path: Path) -> Generator[sqlite3.Connection]:
    """Open the database, created if needed, and close it at the end."""
    connection = sqlite3.connect(path)
    try:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(SCHEMA)
        _add_missing_columns(connection)
        yield connection
    finally:
        connection.close()


def _add_missing_columns(connection: sqlite3.Connection) -> None:
    """Update a database created before the seats or the libraries were stored."""
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(events)")}
    if "seats" not in columns:
        connection.execute("ALTER TABLE events ADD COLUMN seats TEXT")
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(venues)")}
    if "has_books" not in columns:
        connection.execute("ALTER TABLE venues ADD COLUMN has_books INTEGER NOT NULL DEFAULT 0")


def save_collection(
    connection: sqlite3.Connection,
    venue: Venue,
    events: Sequence[Event],
    report: CollectionReport,
    today: date,
) -> None:
    """Save the result of one collection.

    The upcoming events of the venue are replaced, so that a cancelled event
    disappears. After a failure they are kept: an agenda from yesterday is
    better than an empty one. The seats left are forgotten, because they change
    faster than the dates. Past events are never deleted; those that a website
    still lists are ignored, or each night would save them again.
    """
    with connection:  # everything is saved, or nothing
        connection.execute(
            "INSERT INTO venues VALUES"
            " (:slug, :name, :address, :latitude, :longitude, :website, :has_books)"
            " ON CONFLICT (slug) DO UPDATE SET name = :name, address = :address,"
            " latitude = :latitude, longitude = :longitude, website = :website,"
            " has_books = :has_books",
            venue.model_dump(mode="json"),
        )
        connection.execute(
            "INSERT OR REPLACE INTO reports VALUES (?, ?, ?, ?)",
            (venue.slug, report.finished_at.isoformat(), report.event_count, report.error),
        )
        if report.succeeded:
            connection.execute(
                "DELETE FROM events WHERE venue = ? AND last_day >= ?",
                (venue.slug, today.isoformat()),
            )
            connection.executemany(
                "INSERT INTO events VALUES"
                " (:venue, :title, :category, :url, :starts_at, :first_day, :last_day, :seats)",
                [row for row in map(_to_row, events) if row["last_day"] >= today.isoformat()],
            )
        else:
            connection.execute("UPDATE events SET seats = NULL WHERE venue = ?", (venue.slug,))


def read_venues(connection: sqlite3.Connection) -> list[Venue]:
    """Read all venues, in alphabetical order."""
    rows = connection.execute("SELECT * FROM venues ORDER BY name")
    return [Venue.model_validate(dict(row)) for row in rows]


def read_events(connection: sqlite3.Connection, since: date) -> list[TimedEvent | PeriodEvent]:
    """Read the events not finished on a given day, in chronological order."""
    rows = connection.execute(
        "SELECT * FROM events WHERE last_day >= ? ORDER BY first_day, starts_at, title",
        (since.isoformat(),),
    )
    return [_from_row(row) for row in rows]


def read_reports(connection: sqlite3.Connection) -> list[CollectionReport]:
    """Read the last collection of each venue."""
    rows = connection.execute("SELECT * FROM reports ORDER BY venue")
    return [CollectionReport.model_validate(dict(row)) for row in rows]


def _to_row(event: Event) -> EventRow:
    if isinstance(event, TimedEvent):
        starts_at = event.starts_at.isoformat()
        first_day = last_day = event.starts_at.date()
    elif isinstance(event, PeriodEvent):
        starts_at = None
        first_day, last_day = event.first_day, event.last_day
    else:
        msg = f"Unknown kind of event: {type(event).__name__}"
        raise TypeError(msg)
    return {
        "venue": event.venue,
        "title": event.title,
        "category": event.category,
        "url": str(event.url),
        "starts_at": starts_at,
        "first_day": first_day.isoformat(),
        "last_day": last_day.isoformat(),
        "seats": event.seats if isinstance(event, TimedEvent) else None,
    }


def _from_row(row: sqlite3.Row) -> TimedEvent | PeriodEvent:
    fields = dict(row)
    if fields["starts_at"] is None:
        del fields["starts_at"], fields["seats"]
        return PeriodEvent.model_validate(fields)
    del fields["first_day"], fields["last_day"]
    return TimedEvent.model_validate(fields)
