"""Background of the map: the city, the river, the canals and the main streets.

It is drawn once with ``uv run agenda_toulouse basemap`` and kept in the project
(``templates/basemap.svg``), so that visitors do not depend on a map service that
would see them. The data comes from IGN (BD TOPO, Open Licence 2.0):
https://geoservices.ign.fr/bdtopo.

Positions are in metres, from the north-west corner of the map.
"""

from collections import defaultdict
from collections.abc import Iterable, Iterator, Sequence
from itertools import pairwise
from math import cos, hypot, radians
from typing import Any

import httpx

SERVICE = "https://data.geopf.fr/wfs/ows"
PAGE_SIZE = 1000

WEST, SOUTH, EAST, NORTH = 1.35, 43.53, 1.52, 43.67
CITY_AREA = f"BBOX(geometrie,{WEST},{SOUTH},{EAST},{NORTH},'EPSG:4326')"
CENTRE_AREA = "BBOX(geometrie,1.415,43.590,1.470,43.620,'EPSG:4326')"

METRES_PER_DEGREE = 111_195
SMALLEST_SHAPE = 40  # metres: anything smaller would only be a dot

# Name of the shape in the drawing, IGN layer, filter.
LAYERS = [
    ("city", "commune", "code_insee = '31555'"),
    (
        "water",
        "surface_hydrographique",
        f"nature IN ('Canal', 'Ecoulement naturel') AND {CITY_AREA}",
    ),
    ("small-streets", "troncon_de_route", f"importance = '4' AND {CENTRE_AREA}"),
    ("streets", "troncon_de_route", f"importance = '3' AND {CITY_AREA}"),
    ("main-streets", "troncon_de_route", f"importance IN ('1', '2') AND {CITY_AREA}"),
]

type Point = tuple[int, int]


def project(longitude: float, latitude: float) -> Point:
    """Return the position on the map, in metres. Exact enough for a single city."""
    x = (longitude - WEST) * cos(radians(43.6)) * METRES_PER_DEGREE
    y = (NORTH - latitude) * METRES_PER_DEGREE
    return round(x), round(y)


def draw_basemap(client: httpx.Client) -> str:
    """Download the shapes and return them as SVG paths."""
    paths = []
    for name, layer, condition in LAYERS:
        lines = [
            line for shape in _download(client, layer, condition) for line in read_lines(shape)
        ]
        if name.endswith("streets"):
            lines = join_lines(lines)
        data = "".join(draw_line(simplify(line)) for line in lines if _size(line) >= SMALLEST_SHAPE)
        paths.append(f'<path id="{name}" d="{data}"/>')
    return "\n".join(paths) + "\n"


def _download(client: httpx.Client, layer: str, condition: str) -> Iterator[dict[str, Any]]:
    start = 0
    while True:
        response = client.get(
            SERVICE,
            params={
                "SERVICE": "WFS",
                "VERSION": "2.0.0",
                "REQUEST": "GetFeature",
                "TYPENAMES": f"BDTOPO_V3:{layer}",
                "CQL_FILTER": condition,
                "SRSNAME": "EPSG:4326",
                "OUTPUTFORMAT": "application/json",
                "COUNT": PAGE_SIZE,
                "STARTINDEX": start,
            },
        )
        features = response.raise_for_status().json()["features"]
        yield from (feature["geometry"] for feature in features)
        if len(features) < PAGE_SIZE:
            return
        start += PAGE_SIZE


def read_lines(geometry: dict[str, Any]) -> Iterator[list[Point]]:
    """Return the lines of a GeoJSON shape, whatever its nesting."""

    def walk(coordinates: list[Any]) -> Iterator[list[Point]]:
        if isinstance(coordinates[0][0], int | float):
            yield [project(longitude, latitude) for longitude, latitude, *_ in coordinates]
        else:
            for part in coordinates:
                yield from walk(part)

    yield from walk(geometry["coordinates"])


def join_lines(lines: Iterable[list[Point]]) -> list[list[Point]]:
    """Join the lines that follow each other: a street is cut at each crossing."""
    waiting = dict(enumerate(lines))
    lines_at = defaultdict(list)
    for index, line in waiting.items():
        lines_at[line[0]].append(index)
        lines_at[line[-1]].append(index)

    def extend(line: list[Point]) -> list[Point]:
        while following := [index for index in lines_at[line[-1]] if index in waiting]:
            added = waiting.pop(following[0])
            line = line + (added if added[0] == line[-1] else added[::-1])[1:]
        return line

    joined = []
    while waiting:
        _, line = waiting.popitem()
        # Extend one end, then the other.
        joined.append(extend(extend(line)[::-1]))
    return joined


def simplify(line: Sequence[Point], tolerance: float = 6) -> list[Point]:
    """Remove the points closer than the tolerance to a straight line.

    This is the Ramer-Douglas-Peucker algorithm: keep the farthest point from the
    segment between both ends, then do the same on each side of it.
    """
    if len(line) <= 2:
        return list(line)
    (x1, y1), (x2, y2) = line[0], line[-1]
    length = hypot(x2 - x1, y2 - y1)

    def distance(index: int) -> float:
        x, y = line[index]
        if length == 0:  # closed line, such as an island
            return hypot(x - x1, y - y1)
        return abs((x2 - x1) * (y1 - y) - (x1 - x) * (y2 - y1)) / length

    farthest = max(range(1, len(line) - 1), key=distance)
    if distance(farthest) <= tolerance:
        return [line[0], line[-1]]
    before = simplify(line[: farthest + 1], tolerance)
    return before[:-1] + simplify(line[farthest:], tolerance)


def draw_line(line: Sequence[Point]) -> str:
    """Return SVG commands. Moves are relative, which makes the file smaller."""
    moves = [f"{x - before_x} {y - before_y}" for (before_x, before_y), (x, y) in pairwise(line)]
    x, y = line[0]
    return f"M{x} {y}l{' '.join(moves)}".replace(" -", "-")


def _size(line: Sequence[Point]) -> int:
    xs, ys = zip(*line, strict=True)
    return max(max(xs) - min(xs), max(ys) - min(ys))
