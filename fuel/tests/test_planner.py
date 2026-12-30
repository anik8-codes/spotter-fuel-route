import random
from functools import lru_cache

from django.test import SimpleTestCase

from fuel.services.errors import PlanningError
from fuel.services.planner import plan_purchases


def brute_force(stations, total, tank, penalty):
    """Try every whole-unit purchase at every station (1 unit = 1 mile, mpg = 1)."""

    @lru_cache(maxsize=None)
    def solve(i, fuel):
        mile, price = stations[i]
        following = stations[i + 1][0] if i + 1 < len(stations) else total
        best = float("inf")
        for bought in range(tank - fuel + 1):
            left = fuel + bought - (following - mile)
            if left < 0:
                continue
            cost = bought * price + (penalty if bought else 0)
            if i + 1 < len(stations):
                cost += solve(i + 1, left)
            best = min(best, cost)
        return best

    return solve(0, 0)


class PlannerTests(SimpleTestCase):
    def test_matches_brute_force(self):
        rng = random.Random(7)
        for _ in range(400):
            total, tank, penalty = rng.randint(5, 40), rng.randint(4, 12), rng.choice([0, 3, 10])
            miles = sorted({0, *rng.sample(range(1, total), min(total - 1, rng.randint(1, 8)))})
            stations = [(mile, rng.randint(1, 9)) for mile in miles]
            expected = brute_force(stations, total, tank, penalty)
            try:
                plan = plan_purchases(stations, total, tank, 1, penalty)
            except PlanningError:
                self.assertEqual(expected, float("inf"), (stations, total, tank))
                continue
            actual = sum(p.cost for p in plan) + penalty * len(plan)
            self.assertAlmostEqual(actual, expected, msg=(stations, total, tank, penalty))

    def test_buys_only_what_reaches_cheaper_fuel(self):
        plan = plan_purchases([(0, 4.0), (200, 3.0)], 600, 500, 10)
        self.assertEqual([(p.mile, p.gallons) for p in plan], [(0, 20), (200, 40)])

    def test_total_gallons_cover_the_trip_exactly(self):
        plan = plan_purchases([(0, 3.0), (400, 3.5), (800, 2.9)], 1200, 500, 10)
        self.assertAlmostEqual(sum(p.gallons for p in plan), 120)

    def test_gap_longer_than_range_is_rejected(self):
        with self.assertRaisesMessage(PlanningError, "after mile 100"):
            plan_purchases([(0, 3.0), (100, 3.0), (700, 3.0)], 900, 500, 10)
