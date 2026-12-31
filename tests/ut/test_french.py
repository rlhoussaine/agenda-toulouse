"""Unit tests for the dates in French."""

from datetime import date

import pytest
from hypothesis import given
from hypothesis import strategies as st

from agenda_toulouse.french import format_date, format_day, parse_date

pytestmark = pytest.mark.unit


@given(st.dates())
def test_parse_date_reads_what_we_write(day: date) -> None:
    assert parse_date(format_date(day)) == parse_date(format_day(day)) == day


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
