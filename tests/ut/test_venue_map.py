"""Unit tests for the positions of the venues on the maps."""

import pytest
from tests.ut.factories import make_venue

from agenda_toulouse.venue_map import CENTRE, CITY, LANDMARKS, SUBURBS, Area, draw_maps

pytestmark = pytest.mark.unit


def test_positions_are_percentages() -> None:
    area = Area(west=1.40, south=43.60, east=1.44, north=43.62)
    assert area.locate(1.40, 43.62) == "left:0.0%;top:0.0%"
    assert area.locate(1.41, 43.61) == "left:25.0%;top:50.0%"


def test_each_venue_is_on_one_map() -> None:
    central = make_venue(slug="capitole", longitude=1.4444, latitude=43.6042)
    remote = make_venue(slug="bikini", longitude=1.4835, latitude=43.5480)
    centre, city = draw_maps([remote, central])
    assert [mark.venues for mark in centre.marks] == [{2: central}]
    assert [mark.venues for mark in city.marks] == [{1: remote}]


def test_neighbours_share_a_mark() -> None:
    sorano = make_venue(slug="sorano", longitude=1.4490, latitude=43.5941)
    museum = make_venue(slug="museum", longitude=1.4490, latitude=43.5942)
    cite = make_venue(slug="cite", longitude=1.4498, latitude=43.6040)
    centre, _ = draw_maps([sorano, cite, museum])
    assert [list(mark.venues) for mark in centre.marks] == [[1, 3], [2]]


def test_names_are_on_their_map() -> None:
    assert all(CENTRE.contains(*place) for place in LANDMARKS.values())
    assert all(CITY.contains(*place) for place in SUBURBS.values())
