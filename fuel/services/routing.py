"""The single call to the routing API."""

from dataclasses import dataclass

import requests
from django.conf import settings
from django.core.cache import cache

from .errors import PlanningError, UpstreamError

METERS_PER_MILE = 1609.344
CACHE_SECONDS = 60 * 60 * 24


@dataclass(frozen=True)
class Route:
    points: list  # [(lat, lon), ...]
    miles: float
    hours: float


def get_route(start, finish):
    key = "route:" + ":".join(f"{value:.4f}" for value in (*start, *finish))
    route = cache.get(key)
    if route:
        return route

    # OSRM takes lon,lat.
    path = f"{start[1]:.6f},{start[0]:.6f};{finish[1]:.6f},{finish[0]:.6f}"
    try:
        response = requests.get(
            f"{settings.OSRM_URL}/route/v1/driving/{path}",
            params={"overview": "full", "geometries": "geojson"},
            headers={"User-Agent": "fuel-route-planner/1.0"},
            timeout=15,
        )
        data = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise UpstreamError("Routing service is unavailable.") from exc

    if data.get("code") == "NoRoute":
        raise PlanningError("There is no driving route between these locations.")
    if response.status_code != 200 or data.get("code") != "Ok":
        raise UpstreamError("Routing service returned an error.")

    best = data["routes"][0]
    route = Route(
        points=[(lat, lon) for lon, lat in best["geometry"]["coordinates"]],
        miles=best["distance"] / METERS_PER_MILE,
        hours=best["duration"] / 3600,
    )
    cache.set(key, route, CACHE_SECONDS)
    return route
