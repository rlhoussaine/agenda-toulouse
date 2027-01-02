"""Unit tests for the dates in French."""

from datetime import date, time

import pytest
from hypothesis import given
from hypothesis import strategies as st

from agenda_toulouse.french import (
    format_date,
    format_day,
    format_short_day,
    parse_date,
    read_days,
    read_days_without_year,
    read_hour,
)

pytestmark = pytest.mark.unit


@given(st.dates())
def test_parse_date_reads_what_we_write(day: date) -> None:
    assert parse_date(format_date(day)) == parse_date(format_day(day)) == day


def test_short_day_tells_the_year_only_if_it_changes() -> None:
    today = date(2026, 12, 31)
    assert format_short_day(date(2026, 12, 31), today) == "jeu. 31 déc."
    assert format_short_day(date(2027, 3, 1), today) == "lun. 1er mars 2027"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Dim. 10 janv. 2027", date(2027, 1, 10)),
        ("1 févr. 2027", date(2027, 2, 1)),
        ("3 juil. 2027", date(2027, 7, 3)),
        ("12 mai 2027", date(2027, 5, 12)),
    ],
)
def test_parse_date_reads_short_months(text: str, expected: date) -> None:
    assert parse_date(text) == expected


@pytest.mark.parametrize(
    "text", ["1 jui. 2027", "1 ma 2027", "", "mars 2027", "12 marz 2027", "31 février 2027"]
)
def test_parse_date_refuses_other_texts(text: str) -> None:
    with pytest.raises(ValueError):  # noqa: PT011
        parse_date(text)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Le jeudi 31 décembre 2026 à 21h", ["2026-12-31"]),
        ("Du 1er au 3 mai 2027 de 11h à 17h", ["2027-05-01", "2027-05-02", "2027-05-03"]),
        ("Les mercredis 27 janvier et 03 février 2027 à 10h", ["2027-01-27", "2027-02-03"]),
        ("Du 31 décembre au 1er janvier 2027", ["2026-12-31", "2027-01-01"]),
        ("Du 31 décembre 2026 au 1er janvier 2027", ["2026-12-31", "2027-01-01"]),
        (
            "Du mercredi 13 au samedi 23 janvier 2027 – Les mercredis et samedis",
            ["2027-01-13", "2027-01-16", "2027-01-20", "2027-01-23"],
        ),
        (
            "Du 5 au 6 et du 12 au 13 mars 2027",
            ["2027-03-05", "2027-03-06", "2027-03-12", "2027-03-13"],
        ),
    ],
)
def test_read_days(text: str, expected: list[str]) -> None:
    assert [day.isoformat() for day in read_days(text)] == expected


@pytest.mark.parametrize("text", ["", "Prochainement", "Le 12 mars", "Le 12", "à 21h"])
def test_read_days_refuses_a_sentence_without_a_full_date(text: str) -> None:
    with pytest.raises(ValueError):  # noqa: PT011
        read_days(text)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Le jeudi 31 décembre 2026 à 21h", time(21)),
        ("Mercredi 6 janvier 2027 de 15h30 à 17h", time(15, 30)),
        ("Du 14 janvier au 3 février 2027", None),
    ],
)
def test_read_hour(text: str, expected: time | None) -> None:
    assert read_hour(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Samedi 2 janvier", date(2027, 1, 2)),
        ("Jeudi 31 décembre", date(2026, 12, 31)),
        ("samedi 1er janvier", date(2028, 1, 1)),
    ],
    ids=["this year", "last year", "next year"],
)
def test_weekday_gives_the_missing_year(text: str, expected: date) -> None:
    assert read_days_without_year(text, date(2027, 1, 1)) == [expected]


def test_weekday_of_no_near_year_is_an_error() -> None:
    with pytest.raises(ValueError, match="No year"):
        read_days_without_year("mardi 2 janvier", date(2027, 1, 1))
