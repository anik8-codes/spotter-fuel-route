from django.apps import AppConfig


class FuelConfig(AppConfig):
    name = "fuel"

    def ready(self):
        # Load stations and the gazetteer at boot so the first request is fast.
        from .services import geocode, stations

        if stations.STATIONS_CSV.exists():  # absent only before build_stations
            stations.station_index()
        geocode.gazetteer()
