"""Unit tests for the background of the map."""

from typing import Any

import httpx
import pytest

from agenda_toulouse.basemap import (
    PAGE_SIZE,
    draw_basemap,
    draw_line,
    join_lines,
    project,
    read_lines,
    simplify,
)

pytestmark = pytest.mark.unit


def test_positions_are_in_metres_from_the_north_west_corner() -> None:
    assert project(1.35, 43.67) == (0, 0)
    # A hundredth of a degree is about 1.1 km to the south, 0.8 km to the east.
    assert project(1.36, 43.66) == (805, 1112)


def test_lines_are_read_whatever_the_nesting() -> None:
    line = [[1.35, 43.67, 120.5], [1.36, 43.66, 121.0]]
    expected = [[(0, 0), (805, 1112)]]
    assert list(read_lines({"coordinates": line})) == expected
    assert list(read_lines({"coordinates": [[line]]})) == expected


def test_pieces_of_a_street_are_joined_in_any_direction() -> None:
    pieces = [[(2, 0), (1, 0)], [(2, 0), (3, 0)], [(0, 0), (1, 0)], [(9, 9), (8, 8)]]
    joined = {tuple(min(line, line[::-1])) for line in join_lines(pieces)}
    assert joined == {((0, 0), (1, 0), (2, 0), (3, 0)), ((8, 8), (9, 9))}


def test_a_closed_street_is_joined_once() -> None:
    [line] = join_lines([[(0, 0), (1, 0)], [(1, 0), (1, 1)], [(1, 1), (0, 0)]])
    assert line[0] == line[-1]
    assert len(line) == 4


def test_only_the_points_that_matter_are_kept() -> None:
    assert simplify([(0, 0), (50, 2), (100, 0)]) == [(0, 0), (100, 0)]
    assert simplify([(0, 0), (50, 40), (100, 0)]) == [(0, 0), (50, 40), (100, 0)]


def test_a_closed_line_keeps_its_shape() -> None:
    square = [(0, 0), (100, 0), (100, 100), (0, 100), (0, 0)]
    assert simplify(square) == square


def test_a_line_is_drawn_with_relative_moves() -> None:
    assert draw_line([(10, 20), (15, 18), (12, 18)]) == "M10 20l5-2-3 0"


def test_all_pages_are_downloaded() -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        start = int(request.url.params["STARTINDEX"])
        shape: dict[str, Any] = {"coordinates": [[1.35, 43.67], [1.36, 43.66]]}
        count = PAGE_SIZE if start == 0 else 1
        return httpx.Response(200, json={"features": [{"geometry": shape}] * count})

    with httpx.Client(transport=httpx.MockTransport(answer)) as client:
        drawing = draw_basemap(client)
    assert drawing.count("<path") == 5
    [city, *_] = drawing.splitlines()
    assert city.count("M0 0l805 1112") == PAGE_SIZE + 1
