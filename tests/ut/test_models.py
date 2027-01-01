"""Unit tests for the data models."""

from datetime import UTC, date, datetime

import pytest
from pydantic import ValidationError
from tests.ut.factories import make_period_event, make_timed_event, make_venue

from agenda_toulouse.models import CollectionReport

pytestmark = pytest.mark.unit


def test_venue_accepts_a_place_in_toulouse() -> None:
    assert make_venue().slug == "salle-exemple"


def test_venue_rejects_swapped_coordinates() -> None:
    with pytest.raises(ValidationError):
        make_venue(latitude=1.44, longitude=43.60)


@pytest.mark.parametrize("slug", ["", "Salle Exemple", "théâtre", "salle--exemple", "-salle"])
def test_venue_rejects_invalid_slug(slug: str) -> None:
    with pytest.raises(ValidationError):
        make_venue(slug=slug)


@pytest.mark.parametrize(
    ("utc", "expected_hour"),
    [
        (datetime(2027, 1, 15, 19, 30, tzinfo=UTC), 20),  # winter: UTC+1
        (datetime(2027, 7, 15, 19, 30, tzinfo=UTC), 21),  # summer: UTC+2
    ],
    ids=["winter", "summer"],
)
def test_start_time_is_converted_to_paris_time(utc: datetime, expected_hour: int) -> None:
    event = make_timed_event(starts_at=utc)
    assert event.starts_at.hour == expected_hour
    assert event.starts_at == utc


def test_start_time_without_time_zone_is_rejected() -> None:
    with pytest.raises(ValidationError, match="timezone"):
        make_timed_event(starts_at="2027-01-15T20:30:00")


def test_title_is_stripped() -> None:
    assert make_timed_event(title="  Le Cid \n").title == "Le Cid"


def test_blank_title_is_rejected() -> None:
    with pytest.raises(ValidationError):
        make_timed_event(title="   ")


def test_unknown_field_is_rejected() -> None:
    with pytest.raises(ValidationError):
        make_timed_event(description="Texte protégé par le droit d'auteur")


def test_period_can_last_a_single_day() -> None:
    day = date(2027, 3, 1)
    assert make_period_event(day, day).last_day == day


def test_period_cannot_end_before_it_starts() -> None:
    with pytest.raises(ValidationError, match="is before first_day"):
        make_period_event(date(2027, 3, 2), date(2027, 3, 1))


@pytest.mark.parametrize(
    ("error", "succeeded"),
    [(None, True), ("HTTP 503", False)],
    ids=["green", "red"],
)
def test_report_succeeds_when_there_is_no_error(error: str | None, *, succeeded: bool) -> None:
    report = CollectionReport(
        venue="salle-exemple", finished_at=datetime(2027, 1, 1, tzinfo=UTC), error=error
    )
    assert report.succeeded is succeeded


def test_invisible_characters_are_removed_from_titles() -> None:
    assert (
        make_timed_event(title="Naissance \x08des pieuvres\x08").title == "Naissance des pieuvres"
    )
