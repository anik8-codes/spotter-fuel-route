from unittest import mock

from django.core.cache import cache
from django.test import SimpleTestCase

from fuel.services import geocode
from fuel.services.errors import LocationError


def osrm_response(coordinates, miles):
    response = mock.Mock(status_code=200)
    response.json.return_value = {
        "code": "Ok",
        "routes": [
            {
                "geometry": {"coordinates": coordinates},
                "distance": miles * 1609.344,
                "duration": miles / 60 * 3600,
            }
        ],
    }
    return response


# Chicago -> Effingham -> St. Louis, as [lon, lat].
ROUTE = [[-87.65, 41.85], [-88.55, 39.12], [-90.20, 38.63]]


class GeocodeTests(SimpleTestCase):
    def test_offline_formats(self):
        for text in ("Chicago, IL", "chicago, illinois", "60601", "41.88,-87.63"):
            with mock.patch("requests.get") as get:
                lat, lon = geocode.resolve(text)
            get.assert_not_called()
            self.assertAlmostEqual(lat, 41.85, delta=0.2, msg=text)

    def test_saint_spellings_are_one_city(self):
        with mock.patch("requests.get") as get:
            points = {geocode.resolve(f"{name}, MO") for name in ("St Louis", "St. Louis", "Saint Louis")}
        get.assert_not_called()
        self.assertEqual(len(points), 1)

    def test_outside_usa_is_rejected(self):
        for text in ("51.50,-0.12", "00000"):
            with self.assertRaises(LocationError):
                geocode.resolve(text)


class RouteApiTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def test_plan_uses_one_routing_call_and_is_consistent(self):
        with mock.patch("requests.get", return_value=osrm_response(ROUTE, 300)) as get:
            body = {"start": "Chicago, IL", "finish": "St Louis, MO"}
            response = self.client.post("/api/route/", body, content_type="application/json")
            self.client.get(response.json()["map_url"])  # served from the route cache
        data = response.json()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(get.call_count, 1)
        self.assertEqual(data["total_gallons"], 30)
        self.assertEqual(data["fuel_stops"][0]["mile"], 0)
        self.assertAlmostEqual(
            data["total_fuel_cost"], sum(s["cost"] for s in data["fuel_stops"]), delta=0.02
        )

    def test_missing_field(self):
        response = self.client.get("/api/route/?start=Chicago, IL")
        self.assertEqual(response.status_code, 400)
        self.assertIn("finish", response.json())

    def test_routing_outage_is_a_502(self):
        import requests

        with mock.patch("requests.get", side_effect=requests.Timeout):
            response = self.client.get("/api/route/?start=60601&finish=63101")
        self.assertEqual(response.status_code, 502)
