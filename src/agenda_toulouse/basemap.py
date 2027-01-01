"""Background of the map: Toulouse, cut out of the map of the world of OpenStreetMap.

It is downloaded once with ``uv run agenda_toulouse basemap`` and kept in the project
(``map/toulouse.pmtiles``), so that visitors do not depend on a map service that
would see them.

Protomaps publishes the data of OpenStreetMap every day as a single file of more than
100 GB, in the PMTiles format: squares of map ("tiles"), with an index to find them.
Only the parts of the file that matter are downloaded. https://docs.protomaps.com
"""

import gzip
import logging
from collections.abc import Iterator
from datetime import date, timedelta
from functools import cache
from math import asinh, pi, radians, tan
from pathlib import Path

import httpx
from pmtiles.reader import Reader
from pmtiles.tile import zxy_to_tileid
from pmtiles.writer import write

logger = logging.getLogger(__name__)

BUILDS = "https://build.protomaps.com"
DAYS_KEPT = 7  # older builds are removed from the server

WEST, SOUTH, EAST, NORTH = 1.34, 43.52, 1.53, 43.67
# From the whole city to the name of each street. The map enlarges the last one.
ZOOMS = range(10, 16)
# The other layers, such as the buildings and the shops, would make the file twice as big.
LAYERS = {"landuse", "water", "roads", "places"}

type Tile = tuple[int, int, int]


def list_tiles() -> Iterator[Tile]:
    """Return the zoom, the column and the row of each tile of Toulouse."""
    for zoom in ZOOMS:
        left, top = find_tile(WEST, NORTH, zoom)
        right, bottom = find_tile(EAST, SOUTH, zoom)
        for column in range(left, right + 1):
            for row in range(top, bottom + 1):
                yield zoom, column, row


def find_tile(longitude: float, latitude: float, zoom: int) -> tuple[int, int]:
    """Return the column and the row of the tile of a place (Web Mercator projection)."""
    size = 2**zoom
    column = (longitude + 180) / 360 * size
    row = (1 - asinh(tan(radians(latitude))) / pi) / 2 * size
    return int(column), int(row)


def find_build(client: httpx.Client, today: date) -> str:
    """Return the address of the last map of the world."""
    for age in range(DAYS_KEPT):
        url = f"{BUILDS}/{today - timedelta(days=age):%Y%m%d}.pmtiles"
        if client.head(url).is_success:
            return url
    msg = f"No map less than {DAYS_KEPT} days old on {BUILDS}"
    raise LookupError(msg)


def keep_layers(content: bytes) -> bytes:
    """Remove the layers that the map does not show from a tile.

    A tile is a list of layers in the Protocol Buffers format. Each one is made of a
    tag (1 byte), its length, then its content, which starts with its name:
    https://github.com/mapbox/vector-tile-spec/tree/master/2.1
    """
    tile = gzip.decompress(content)
    kept = b""
    start = 0
    while start < len(tile):
        length, body = read_number(tile, start + 1)
        name_length, name = read_number(tile, body + 1)
        end = body + length
        if tile[name : name + name_length].decode() in LAYERS:
            kept += tile[start:end]
        start = end
    return gzip.compress(kept, mtime=0)


def read_number(data: bytes, position: int) -> tuple[int, int]:
    """Read a Protocol Buffers number: 7 bits per byte, the lowest first.

    Returns:
        The number, and the position after it.
    """
    number = shift = 0
    while True:
        byte = data[position]
        number |= (byte & 0x7F) << shift
        position += 1
        shift += 7
        if byte < 0x80:  # no other byte follows
            return number, position


def download_basemap(client: httpx.Client, url: str, output: Path) -> None:
    """Copy the tiles of Toulouse into a small PMTiles file."""

    @cache  # the index is read again for each tile
    def read_bytes(offset: int, length: int) -> bytes:
        response = client.get(url, headers={"Range": f"bytes={offset}-{offset + length - 1}"})
        if response.raise_for_status().status_code != httpx.codes.PARTIAL_CONTENT:
            msg = "The server does not send parts of a file"
            raise ValueError(msg)
        return response.content

    world = Reader(read_bytes)
    header = world.header() | {
        "min_lon_e7": round(WEST * 1e7),
        "min_lat_e7": round(SOUTH * 1e7),
        "max_lon_e7": round(EAST * 1e7),
        "max_lat_e7": round(NORTH * 1e7),
    }
    metadata = world.metadata()
    # Download everything before writing: an error must not damage the current map.
    tiles = {zxy_to_tileid(*tile): world.get(*tile) for tile in list_tiles()}
    with write(output) as city:
        for number, content in sorted(tiles.items()):
            if content is not None:
                city.write_tile(number, keep_layers(content))
        city.finalize(header, metadata)
    logger.info("Map of Toulouse copied from %s", url)
