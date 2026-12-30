"""Glue: locations -> route -> stations -> plan."""

from dataclasses import replace

from django.conf import settings

from . import geocode, planner, routing, stations
from .errors import PlanningError

# The first fill-up happens at the cheapest station this close to the start.
START_RADIUS_MILES = 25
MAP_POINTS = 1500


def _start_at_origin(found, origin):
    """Add the departure fill-up as the candidate at mile 0.

    Normally that is the cheapest station near the start. Some areas have none in
    the price list; then the tank is filled at the start itself, priced like the
    first station down the road, and the stop says so.
    """
    nearby = [item for item in found if item[0] <= START_RADIUS_MILES]
    if nearby:
        first = min(nearby, key=lambda item: item[2].price)
        return [(0.0, first[1], first[2]), *(item for item in found if item[0] > first[0])]
    if not found or found[0][0] > settings.VEHICLE_RANGE_MILES:
        raise PlanningError("No fuel station found within range of the start.")
    reference = found[0][2]
    departure = replace(
        reference,
        name=f"Departure fill-up (price of {reference.name}, {reference.city} {reference.state})",
        address="Start location",
        city="",
        state="",
        lat=origin[0],
        lon=origin[1],
    )
    return [(0.0, 0.0, departure), *found]


def _thin(points, limit=MAP_POINTS):
    """Fewer vertices for the response; the plan itself uses the full line."""
    step = max(1, len(points) // limit)
    thinned = points[::step]
    if thinned[-1] != points[-1]:
        thinned.append(points[-1])
    return thinned


def plan_trip(start, finish):
    origin = geocode.resolve(start)
    destination = geocode.resolve(finish)
    route = routing.get_route(origin, destination)

    found = _start_at_origin(stations.along_route(route), origin)
    purchases = planner.plan_purchases(
        [(mile, station.price) for mile, _, station in found],
        total_miles=route.miles,
        range_miles=settings.VEHICLE_RANGE_MILES,
        mpg=settings.VEHICLE_MPG,
        stop_penalty=settings.STOP_PENALTY_DOLLARS,
    )

    stops = []
    for purchase in purchases:
        _, off_route, station = found[purchase.index]
        stops.append(
            {
                "mile": round(purchase.mile, 1),
                "name": station.name,
                "address": station.address,
                "city": station.city,
                "state": station.state,
                "lat": station.lat,
                "lon": station.lon,
                "off_route_miles": round(off_route, 1),
                "price_per_gallon": round(station.price, 3),
                "gallons": round(purchase.gallons, 2),
                "cost": round(purchase.cost, 2),
            }
        )

    return {
        "start": {"query": start, "lat": origin[0], "lon": origin[1]},
        "finish": {"query": finish, "lat": destination[0], "lon": destination[1]},
        "distance_miles": round(route.miles, 1),
        "duration_hours": round(route.hours, 1),
        "total_gallons": round(route.miles / settings.VEHICLE_MPG, 2),
        "total_fuel_cost": round(sum(p.cost for p in purchases), 2),
        "fuel_stops": stops,
        "route": {
            "type": "LineString",
            "coordinates": [[round(lon, 5), round(lat, 5)] for lat, lon in _thin(route.points)],
        },
    }
