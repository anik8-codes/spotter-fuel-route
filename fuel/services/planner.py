"""Cheapest refuelling plan for a fixed route.

Minimises fuel money plus a fixed penalty per stop. The penalty stands for the
driver's time and stops the plan from pulling over to buy half a gallon that is
two cents cheaper.

For any chosen set of stops, an optimal plan either fills the tank at a stop or
buys just enough to reach the next one empty. So the only fuel levels a driver
can arrive with are 0 and "a full tank minus the last leg", which makes an exact
dynamic program over (station, fuel on arrival) small enough to run per request.
"""

from dataclasses import dataclass

from .errors import PlanningError


@dataclass(frozen=True)
class Purchase:
    index: int  # position in the candidates passed to plan_purchases
    mile: float
    gallons: float
    price: float

    @property
    def cost(self):
        return self.gallons * self.price


def plan_purchases(candidates, total_miles, range_miles, mpg, stop_penalty=0.0):
    """candidates: [(mile, price)] sorted by mile. The tank starts empty at mile 0,
    so candidates[0] must be the station used to fill up at the start."""
    if not candidates or candidates[0][0] > 0:
        raise PlanningError("No fuel station is available at the start of the route.")

    # Among stations at the same mile only the cheapest can ever be worth using.
    best_at = {}
    for index, (mile, price) in enumerate(candidates):
        if mile < total_miles and (mile not in best_at or price < best_at[mile][0]):
            best_at[mile] = (price, index)
    stops = [(mile, price, index) for mile, (price, index) in sorted(best_at.items())]

    # plans[i][fuel] = (cost to finish, miles bought here, next stop, fuel on arrival there)
    # where fuel is measured in miles of range. arrivals[i] lists reachable fuel levels.
    arrivals = [set() for _ in stops]
    arrivals[0].add(0.0)
    for i, (mile, _, _) in enumerate(stops):
        if not arrivals[i]:
            continue
        for j in range(i + 1, len(stops)):
            leg = stops[j][0] - mile
            if leg > range_miles:
                break
            arrivals[j].update((0.0, range_miles - leg))

    plans = [{} for _ in stops]
    for i in range(len(stops) - 1, -1, -1):
        mile, price, _ = stops[i]
        per_mile = price / mpg
        ahead = []  # (next stop, leg, best cost if arriving empty, best cost if filled here)
        for j in range(i + 1, len(stops)):
            leg = stops[j][0] - mile
            if leg > range_miles:
                break
            ahead.append((j, leg, plans[j].get(0.0), plans[j].get(range_miles - leg)))

        for fuel in arrivals[i]:
            best = None
            to_end = total_miles - mile
            if to_end <= range_miles:
                bought = max(0.0, to_end - fuel)
                best = (bought * per_mile, bought, None, 0.0)
            for j, leg, empty, full in ahead:
                if empty and fuel < leg:
                    cost = (leg - fuel) * per_mile + empty[0]
                    if best is None or cost < best[0]:
                        best = (cost, leg - fuel, j, 0.0)
                if full:
                    cost = (range_miles - fuel) * per_mile + full[0]
                    if best is None or cost < best[0]:
                        best = (cost, range_miles - fuel, j, range_miles - leg)
            if best:
                penalty = stop_penalty if best[1] > 0 else 0.0
                plans[i][fuel] = (best[0] + penalty, *best[1:])

    if 0.0 not in plans[0]:
        furthest = max(mile for i, (mile, _, _) in enumerate(stops) if arrivals[i])
        raise PlanningError(
            f"No fuel station within {range_miles:.0f} miles after mile {furthest:.0f}."
        )

    purchases, current, fuel = [], 0, 0.0
    while current is not None:
        _, bought, following, arriving = plans[current][fuel]
        mile, price, index = stops[current]
        if bought > 1e-9:
            purchases.append(Purchase(index, mile, bought / mpg, price))
        current, fuel = following, arriving
    return purchases
