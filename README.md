# Fuel route planner

A Django API that takes a start and finish in the USA and returns the driving
route, where to refuel along it, and what the fuel costs. Vehicle range is 500
miles at 10 mpg; prices come from the supplied truck stop list.

## Run

Python 3.12+ (Django 6.1).

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py runserver
```

`data/stations.csv` is committed. Rebuild it from the raw price list with
`python manage.py build_stations`. Tests: `python manage.py test`.

## API

`GET /api/route/?start=New York, NY&finish=Los Angeles, CA`, or `POST /api/route/`
with `{"start": "...", "finish": "..."}`.

A location can be `City, ST`, a ZIP code, `lat,lon`, or a street address.

```json
{
  "distance_miles": 2798.6,
  "duration_hours": 49.8,
  "total_gallons": 279.86,
  "total_fuel_cost": 853.31,
  "fuel_stops": [
    {
      "mile": 395.5,
      "name": "SHEETZ #639",
      "address": "I-80 Exit 223",
      "city": "Youngstown",
      "state": "OH",
      "lat": 41.07757,
      "lon": -80.68031,
      "off_route_miles": 4.9,
      "price_per_gallon": 3.059,
      "gallons": 45.89,
      "cost": 140.39
    }
  ],
  "route": {
    "type": "LineString",
    "coordinates": [
      [
        -73.98297,
        40.75524
      ],
      [
        -73.98853,
        40.75922
      ]
    ]
  },
  "map_url": "http://localhost:8000/api/route/map/?start=...&finish=..."
}
```

(Trimmed to one stop and two route points.) Open `map_url` in a browser to see the route and
stops. Errors return `{"error": "..."}`: `400` unknown or non-US location, `422`
no route or no fuel within range, `502` routing or geocoding service down.

## External API calls

| Request | Calls |
|---|---|
| `City, ST`, ZIP or coordinates | 1 (OSRM route) |
| Street address | 1 route + 1 Nominatim lookup per address |
| Repeat of a recent trip, including its map | 0 |

## How it works

1. **Stations are geocoded ahead of time.** The price list has no coordinates,
   so `build_stations` places each truck stop at its city, using an offline ZIP
   code gazetteer. No geocoding happens per request for stations.
2. **Route.** One OSRM request returns the geometry and distance.
3. **Matching.** The route is sampled every mile and checked against a grid of
   stations; those within 10 miles are kept with their mile marker.
4. **Planning.** A dynamic program over (station, fuel on arrival) minimises fuel
   money plus `$3` per stop. An optimal plan always either fills the tank or
   arrives at the next stop empty, so only those fuel levels need to be tried.
   The tests compare it with brute force on random cases.

The per-stop cost is why the plan does not pull over for a gallon or two. On New
York to Los Angeles, pure cheapest fuel takes 20 stops for $848.67; this takes 8
for $853.31. Set `STOP_PENALTY_DOLLARS = 0` for the former.

Matching and planning take about 50 ms on that route. The rest of the response
time is the routing service.

## Assumptions and limits

- The tank starts empty and is first filled near the start, so the total cost
  covers every mile driven. The vehicle may arrive empty.
- Where no listed station is within 25 miles of the start, the departure fill-up
  is priced like the first station on the route, and is labelled that way.
- Station positions are city centres, not exact highway exits.
- A truck stop listed more than once keeps its lowest price. Canadian rows are
  left out.
- Public OSRM and Nominatim servers are meant for light use. Set `OSRM_URL` and
  `NOMINATIM_URL` to self-hosted instances for real traffic, and use a shared
  cache instead of local memory when running several processes.
