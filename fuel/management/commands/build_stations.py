import csv
from collections import Counter

from django.conf import settings
from django.core.management.base import BaseCommand

from fuel.services.geocode import US_STATE_CODES, city_key, gazetteer

FIELDS = ["id", "name", "address", "city", "state", "price", "lat", "lon"]


class Command(BaseCommand):
    help = "Geocode data/fuel-prices.csv offline into data/stations.csv."

    def handle(self, *args, **options):
        cities, _, _ = gazetteer()
        stations, skipped = {}, Counter()
        with open(settings.BASE_DIR / "data" / "fuel-prices.csv", newline="") as handle:
            for row in csv.DictReader(handle):
                city, state = row["City"].strip(), row["State"].strip()
                if state not in US_STATE_CODES:
                    skipped["outside the USA"] += 1
                    continue
                point = cities.get(city_key(city, state))
                if not point:
                    skipped["unknown city"] += 1
                    continue
                station_id = int(row["OPIS Truckstop ID"])
                price = float(row["Retail Price"])
                known = stations.get(station_id)
                # Truckstops listed several times keep their lowest price.
                if known:
                    skipped["duplicate listing"] += 1
                    if known["price"] <= price:
                        continue
                stations[station_id] = {
                    "id": station_id,
                    "name": row["Truckstop Name"].strip(),
                    "address": " ".join(row["Address"].split()),
                    "city": city,
                    "state": state,
                    "price": price,
                    "lat": round(point[0], 5),
                    "lon": round(point[1], 5),
                }

        with open(settings.BASE_DIR / "data" / "stations.csv", "w", newline="") as handle:
            writer = csv.DictWriter(handle, FIELDS)
            writer.writeheader()
            writer.writerows(stations[key] for key in sorted(stations))
        self.stdout.write(f"{len(stations)} stations written, skipped: {dict(skipped)}")
