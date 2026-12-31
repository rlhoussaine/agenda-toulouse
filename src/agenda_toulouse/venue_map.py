"""Position of the venues on the two maps: the city centre and the whole city.

Most venues are in the centre, where their marks would overlap on a single map.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from math import dist

from agenda_toulouse.basemap import EAST, NORTH, SOUTH, WEST, project
from agenda_toulouse.models import Venue


@dataclass(frozen=True)
class Area:
    """A part of the city, delimited by its longitudes and latitudes."""

    west: float
    south: float
    east: float
    north: float

    def contains(self, longitude: float, latitude: float) -> bool:
        """Tell whether a place is in the area."""
        return self.west <= longitude <= self.east and self.south <= latitude <= self.north

    @property
    def width(self) -> int:
        """Width in metres."""
        return project(self.east, self.north)[0] - project(self.west, self.north)[0]

    @property
    def view_box(self) -> str:
        """Part of the background to show, for the ``viewBox`` of the drawing."""
        left, top = project(self.west, self.north)
        right, bottom = project(self.east, self.south)
        return f"{left} {top} {right - left} {bottom - top}"

    def locate(self, longitude: float, latitude: float) -> str:
        """Return a position in the area as CSS, in percentages."""
        left, top = project(self.west, self.north)
        right, bottom = project(self.east, self.south)
        x, y = project(longitude, latitude)
        return f"left:{(x - left) / (right - left):.1%};top:{(y - top) / (bottom - top):.1%}"


CENTRE = Area(west=1.4215, south=43.5905, east=1.4595, north=43.6150)
CITY = Area(west=WEST, south=SOUTH, east=EAST, north=NORTH)

# A few names help to find one's way.
LANDMARKS = {
    "Capitole": (1.4395, 43.6052),
    "Saint-Cyprien": (1.4255, 43.5966),
    "Gare Matabiau": (1.4537, 43.6126),
    "Les Carmes": (1.4452, 43.5955),
    "Garonne": (1.4365, 43.6025),
}
SUBURBS = {
    "Purpan": (1.3990, 43.6090),
    "Minimes": (1.4360, 43.6260),
    "Borderouge": (1.4511, 43.6495),
    "Montaudran": (1.4900, 43.5700),
    "Le Mirail": (1.3990, 43.5740),
    "Ramonville": (1.4790, 43.5385),
}

# Venues closer than this share of the width of the map have a single mark.
CLOSE = 0.06


@dataclass(frozen=True)
class Mark:
    """A mark on a map, with the numbers of its venues in the list."""

    position: str
    venues: dict[int, Venue]


@dataclass(frozen=True)
class VenueMap:
    """One of the maps, ready to be displayed."""

    title: str
    area: Area
    marks: list[Mark]
    names: dict[str, str]


def draw_maps(venues: Sequence[Venue]) -> list[VenueMap]:
    """Place each venue on the map of the centre or on the one of the city.

    The numbers are the ranks of the venues, starting at 1.
    """
    numbered = dict(enumerate(venues, start=1))
    central = {
        number: venue
        for number, venue in numbered.items()
        if CENTRE.contains(venue.longitude, venue.latitude)
    }
    others = {number: venue for number, venue in numbered.items() if number not in central}
    return [
        VenueMap(
            title=title,
            area=area,
            marks=_place(area, shown),
            names={name: area.locate(*place) for name, place in names.items()},
        )
        for title, area, shown, names in [
            ("Le centre-ville", CENTRE, central, LANDMARKS),
            ("Autour du centre", CITY, others, SUBURBS),
        ]
    ]


def _place(area: Area, venues: dict[int, Venue]) -> list[Mark]:
    """Give each venue a mark, or add it to the mark of a very close one."""
    groups: list[dict[int, Venue]] = []
    for number, venue in venues.items():
        for group in groups:
            if _distance(venue, next(iter(group.values()))) < CLOSE * area.width:
                group[number] = venue
                break
        else:
            groups.append({number: venue})
    marks = []
    for group in groups:
        first = next(iter(group.values()))
        marks.append(Mark(area.locate(first.longitude, first.latitude), group))
    return marks


def _distance(venue: Venue, other: Venue) -> float:
    return dist(project(venue.longitude, venue.latitude), project(other.longitude, other.latitude))
