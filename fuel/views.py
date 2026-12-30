from urllib.parse import urlencode

from django.shortcuts import render
from django.urls import reverse
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .serializers import TripSerializer
from .services.errors import PlanningError
from .services.trip import plan_trip


def _plan(data):
    serializer = TripSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    return plan_trip(**serializer.validated_data)


@api_view(["GET", "POST"])
def route_view(request):
    data = request.query_params if request.method == "GET" else request.data
    try:
        trip = _plan(data)
    except PlanningError as exc:
        return Response({"error": str(exc)}, status=exc.status_code)
    query = urlencode({"start": trip["start"]["query"], "finish": trip["finish"]["query"]})
    trip["map_url"] = request.build_absolute_uri(f"{reverse('route-map')}?{query}")
    return Response(trip)


@api_view(["GET"])
def map_view(request):
    try:
        trip = _plan(request.query_params)
    except PlanningError as exc:
        return Response({"error": str(exc)}, status=exc.status_code)
    return render(request, "fuel/map.html", {"trip": trip})
