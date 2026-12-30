"""Fuel stations held in memory, and matching them to a route."""

import csv
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from math import ceil

from django.conf import settings

from .geo import miles_between

STATIONS_CSV = settings.BASE_DIR / "data" / "stations.csv"
# Grid cells are larger than the corridor, so checking a cell and its eight
# neighbours is enough to find every station near a point.
CELL_DEGREES = 0.5
SAMPLE_MILES = 1.0


@dataclass(frozen=True)
class Station:
    id: int
    name: str
    address: str
    city: str
    state: str
    price: float
    lat: float
    lon: float


def _cell(lat, lon):
    return int(lat // CELL_DEGREES), int(lon // CELL_DEGREES)


@lru_cache(maxsize=1)
def station_index():
    grid = defaultdict(list)
    with open(STATIONS_CSV, newline="") as handle:
        for row in csv.DictReader(handle):
            station = Station(
                id=int(row["id"]),
                name=row["name"],
                address=row["address"],
                city=row["city"],
                state=row["state"],
                price=float(row["price"]),
                lat=float(row["lat"]),
                lon=float(row["lon"]),
            )
            grid[_cell(station.lat, station.lon)].append(station)
    return dict(grid)


def _sample(points):
    """Yield (mile, lat, lon) along the polyline, never more than SAMPLE_MILES apart."""
    travelled = last = 0.0
    yield 0.0, *points[0]
    for (lat1, lon1), (lat2, lon2) in zip(points, points[1:]):
        length = miles_between(lat1, lon1, lat2, lon2)
        if travelled + length - last >= SAMPLE_MILES:
            steps = ceil(length / SAMPLE_MILES)
            for step in range(1, steps + 1):
                fraction = step / steps
                yield (
                    travelled + length * fraction,
                    lat1 + (lat2 - lat1) * fraction,
                    lon1 + (lon2 - lon1) * fraction,
                )
            last = travelled + length
        travelled += length


def along_route(route, corridor_miles=None):
    """Return [(mile, off_route_miles, station)] sorted by mile."""
    corridor = corridor_miles or settings.CORRIDOR_MILES
    grid = station_index()
    best = {}
    length = 0.0
    for mile, lat, lon in _sample(route.points):
        length = max(length, mile)
        row, column = _cell(lat, lon)
        for d_row in (-1, 0, 1):
            for d_column in (-1, 0, 1):
                for station in grid.get((row + d_row, column + d_column), ()):
                    # Cheap rejection before the trigonometry.
                    if abs(station.lat - lat) > corridor / 60:
                        continue
                    distance = miles_between(lat, lon, station.lat, station.lon)
                    if distance <= corridor and (
                        station.id not in best or distance < best[station.id][1]
                    ):
                        best[station.id] = (mile, distance, station)

    # Straight-line segments run slightly short of road distance; rescale.
    scale = route.miles / length if length else 1.0
    return sorted(
        ((mile * scale, distance, station) for mile, distance, station in best.values()),
        key=lambda item: (item[0], item[2].price),
    )
