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


@pytest.mark.parametrize("text", ["", "mars 2027", "12 marz 2027", "31 février 2027"])
def test_parse_date_refuses_other_texts(text: str) -> None:
    with pytest.raises(ValueError):  # noqa: PT011
        parse_date(text)
