from __future__ import annotations

from uuid import UUID

from django.conf import settings
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from common.errors import InvalidInput, RouteExpired
from planning.models import PlannedRoute
from planning.serializers import PlanRequestSerializer
from planning.service import SLIDER_HOURS, place_payload, plan_trip
from routing.geocoding import search


class HealthView(APIView):
    """Liveness plus whether each provider has what it needs. Makes no external calls."""

    def get(self, request: Request) -> Response:
        has_token = bool(settings.MAPBOX_ACCESS_TOKEN)
        problems = []
        for variable, value, allowed in (
            ("ROUTING_PROVIDER", settings.ROUTING_PROVIDER, ("osrm", "mapbox")),
            ("GEOCODING_PROVIDER", settings.GEOCODING_PROVIDER, ("open_meteo", "mapbox")),
        ):
            if value not in allowed:
                problems.append(f"{variable} must be one of: {', '.join(allowed)}.")
            elif value == "mapbox" and not has_token:
                problems.append(f"{variable} is mapbox, but MAPBOX_ACCESS_TOKEN is not set.")
        return Response(
            {
                "status": "ok" if not problems else "misconfigured",
                "providers": {
                    "routing": settings.ROUTING_PROVIDER,
                    "geocoding": settings.GEOCODING_PROVIDER,
                    "weather": "open_meteo",
                },
                "problems": problems,
            }
        )


class GeocodeView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "geocode"

    def get(self, request: Request) -> Response:
        places = search(request.query_params.get("q", "")[:200])
        return Response({"results": [place_payload(place) for place in places]})


class PlanView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "plan"

    def post(self, request: Request) -> Response:
        serializer = PlanRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(plan_trip(serializer.to_request()))


def _get_route(route_id: UUID) -> PlannedRoute:
    try:
        return PlannedRoute.objects.get(pk=route_id)
    except PlannedRoute.DoesNotExist:
        raise RouteExpired(
            "This route is no longer stored. Routes are kept for 24 hours; plan the trip again."
        ) from None


class RouteView(APIView):
    def get(self, request: Request, route_id: UUID) -> Response:
        return Response(_get_route(route_id).route)


class CheckpointsView(APIView):
    def get(self, request: Request, route_id: UUID) -> Response:
        route = _get_route(route_id).route
        return Response({"route_id": route["id"], "checkpoints": route["checkpoints"]})


class ForecastView(APIView):
    """All 49 hours, or one of them with `?hour=0..48`."""

    def get(self, request: Request, route_id: UUID) -> Response:
        forecast = _get_route(route_id).forecast
        hour = request.query_params.get("hour")
        if hour is not None:
            if not (hour.isascii() and hour.isdigit() and int(hour) <= SLIDER_HOURS):
                message = f"hour must be a whole number from 0 to {SLIDER_HOURS}."
                raise InvalidInput(message, fields={"hour": message})
            forecast = {**forecast, "hours": [forecast["hours"][int(hour)]]}
        return Response(forecast)
