"""Turn user input into coordinates, offline whenever possible."""

import re
from collections import defaultdict
from functools import lru_cache

import requests
import zipcodes
from django.conf import settings

from .errors import LocationError, UpstreamError
from .geo import miles_between

STATES = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA",
    "colorado": "CO", "connecticut": "CT", "delaware": "DE", "district of columbia": "DC",
    "florida": "FL", "georgia": "GA", "hawaii": "HI", "idaho": "ID", "illinois": "IL",
    "indiana": "IN", "iowa": "IA", "kansas": "KS", "kentucky": "KY", "louisiana": "LA",
    "maine": "ME", "maryland": "MD", "massachusetts": "MA", "michigan": "MI",
    "minnesota": "MN", "mississippi": "MS", "missouri": "MO", "montana": "MT",
    "nebraska": "NE", "nevada": "NV", "new hampshire": "NH", "new jersey": "NJ",
    "new mexico": "NM", "new york": "NY", "north carolina": "NC", "north dakota": "ND",
    "ohio": "OH", "oklahoma": "OK", "oregon": "OR", "pennsylvania": "PA",
    "rhode island": "RI", "south carolina": "SC", "south dakota": "SD", "tennessee": "TN",
    "texas": "TX", "utah": "UT", "vermont": "VT", "virginia": "VA", "washington": "WA",
    "west virginia": "WV", "wisconsin": "WI", "wyoming": "WY",
}
US_STATE_CODES = frozenset(STATES.values())


ABBREVIATIONS = {"st": "saint", "ft": "fort", "mt": "mount"}


def city_key(city, state):
    """So that "St. Louis", "St Louis" and "Saint Louis" are one city."""
    words = re.findall(r"[a-z]+", city.lower())
    return "".join(ABBREVIATIONS.get(word, word) for word in words), state.upper()


@lru_cache(maxsize=1)
def gazetteer():
    """Return (city, state) -> (lat, lon), ZIP -> (lat, lon) and all ZIP points."""
    primary, alternate, by_zip = defaultdict(list), defaultdict(list), {}
    for z in zipcodes.list_all():
        if not z["lat"] or not z["long"] or z["state"] not in US_STATE_CODES:
            continue
        point = float(z["lat"]), float(z["long"])
        by_zip[z["zip_code"]] = point
        primary[city_key(z["city"], z["state"])].append(point)
        for name in z.get("acceptable_cities", []):
            alternate[city_key(name, z["state"])].append(point)

    def centroid(points):
        return tuple(sum(axis) / len(points) for axis in zip(*points))

    # A city's own ZIP codes win over ZIPs that merely accept its name.
    cities = {key: centroid(points) for key, points in {**alternate, **primary}.items()}
    return cities, by_zip, tuple(by_zip.values())


def resolve(text):
    """Accept "lat,lon", a ZIP code, "City, ST" or a free-form US address."""
    text = text.strip()
    cities, by_zip, points = gazetteer()

    coords = re.fullmatch(r"(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)", text)
    if coords:
        lat, lon = float(coords[1]), float(coords[2])
        in_range = -90 <= lat <= 90 and -180 <= lon <= 180
        if not in_range or not any(miles_between(lat, lon, *p) < 60 for p in points):
            raise LocationError(f"'{text}' is not inside the USA.")
        return lat, lon

    if re.fullmatch(r"\d{5}", text):
        if text not in by_zip:
            raise LocationError(f"Unknown ZIP code '{text}'.")
        return by_zip[text]

    parts = [part.strip() for part in text.split(",")]
    if len(parts) == 2:
        state = STATES.get(parts[1].lower(), parts[1].upper())
        point = cities.get(city_key(parts[0], state))
        if point:
            return point

    return _search_nominatim(text)


@lru_cache(maxsize=1024)
def _search_nominatim(text):
    """Fallback for street addresses and landmarks (one extra external call)."""
    try:
        response = requests.get(
            f"{settings.NOMINATIM_URL}/search",
            params={"q": text, "countrycodes": "us", "format": "json", "limit": 1},
            headers={"User-Agent": "fuel-route-planner/1.0"},
            timeout=10,
        )
        response.raise_for_status()
        results = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise UpstreamError("Geocoding service is unavailable.") from exc
    if not results:
        raise LocationError(f"Could not find '{text}' in the USA.")
    return float(results[0]["lat"]), float(results[0]["lon"])
