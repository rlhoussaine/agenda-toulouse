"""Unit tests for the background of the map."""

import gzip
import logging
from datetime import date
from pathlib import Path

import httpx
import pytest
from pmtiles.reader import MemorySource, Reader
from pmtiles.tile import Compression, TileType, zxy_to_tileid
from pmtiles.writer import write

from agenda_toulouse import basemap
from agenda_toulouse.basemap import download_basemap, find_build, find_tile, keep_layers, list_tiles

pytestmark = pytest.mark.unit

CAPITOLE = (1.4442, 43.6043)
BUILD = "https://build.protomaps.com/20270101.pmtiles"


def make_world(path: Path, tiles: dict[basemap.Tile, bytes]) -> bytes:
    """Write a map of the world with a few tiles."""
    with write(path) as world:
        for tile in sorted(tiles, key=lambda tile: zxy_to_tileid(*tile)):
            world.write_tile(zxy_to_tileid(*tile), tiles[tile])
        header = {"tile_type": TileType.MVT, "tile_compression": Compression.GZIP}
        bounds = ("min_lon_e7", "min_lat_e7", "max_lon_e7", "max_lat_e7")
        centre = ("center_zoom", "center_lon_e7", "center_lat_e7")
        world.finalize(header | dict.fromkeys(bounds + centre, 0), {"name": "World"})
    return path.read_bytes()


def make_tile(*names: str) -> bytes:
    """Write a tile, with layers long enough to need a length of two bytes."""
    layers = (b"\x0a" + bytes([len(name)]) + name.encode() + bytes(200) for name in names)
    return gzip.compress(
        b"".join(
            b"\x1a" + bytes([len(layer) % 128 + 128, len(layer) // 128]) + layer for layer in layers
        )
    )


def test_unused_layers_are_removed() -> None:
    kept = keep_layers(make_tile("buildings", "roads", "pois", "water"))
    assert gzip.decompress(kept) == gzip.decompress(make_tile("roads", "water"))


def test_tile_of_a_place() -> None:
    assert find_tile(0, 0, 1) == (1, 1)
    assert find_tile(*CAPITOLE, 12) == (2064, 1495)


def test_tiles_cover_the_city_at_each_zoom() -> None:
    tiles = set(list_tiles())
    assert {zoom for zoom, _, _ in tiles} == {10, 11, 12, 13, 14, 15}
    assert all((zoom, *find_tile(*CAPITOLE, zoom)) in tiles for zoom in basemap.ZOOMS)


def test_last_build_is_found() -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200 if request.url.path == "/20261230.pmtiles" else 404)

    with httpx.Client(transport=httpx.MockTransport(answer)) as client:
        assert find_build(client, date(2027, 1, 1)).endswith("/20261230.pmtiles")
        with pytest.raises(LookupError, match="No map"):
            find_build(client, date(2027, 2, 1))


def test_only_the_tiles_of_the_city_are_copied(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    capitole = (12, 2064, 1495)
    paris = (12, 2074, 1409)
    world = make_world(
        tmp_path / "world.pmtiles", {capitole: make_tile("roads"), paris: make_tile("water")}
    )

    def answer(request: httpx.Request) -> httpx.Response:
        first, last = request.headers["Range"].removeprefix("bytes=").split("-")
        return httpx.Response(206, content=world[int(first) : int(last) + 1])

    output = tmp_path / "toulouse.pmtiles"
    with (
        caplog.at_level(logging.INFO),
        httpx.Client(transport=httpx.MockTransport(answer)) as client,
    ):
        download_basemap(client, BUILD, output)

    city = Reader(MemorySource(output.read_bytes()))
    assert city.get(*capitole) == keep_layers(make_tile("roads"))
    assert city.get(*paris) is None
    assert city.header()["min_lon_e7"] == 13_400_000
    assert city.metadata() == {"name": "World"}
    assert BUILD in caplog.text


def test_the_whole_world_is_never_downloaded(tmp_path: Path) -> None:
    transport = httpx.MockTransport(lambda _request: httpx.Response(200, content=b"PMTiles"))
    with (
        httpx.Client(transport=transport) as client,
        pytest.raises(ValueError, match="parts of a file"),
    ):
        download_basemap(client, BUILD, tmp_path / "toulouse.pmtiles")


def test_map_of_the_project_covers_toulouse() -> None:
    path = Path(basemap.__file__).parent / "map" / "toulouse.pmtiles"
    city = Reader(MemorySource(path.read_bytes()))
    assert all(city.get(zoom, *find_tile(*CAPITOLE, zoom)) for zoom in basemap.ZOOMS)
