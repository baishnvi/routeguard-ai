"""The planning use case: geocode, route, sample, forecast, assess, rank, store."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from django.db import transaction

from common.errors import InvalidInput
from common.timezones import local_iso, resolve_departure, timezone_name_at
from planning.models import PlannedRoute
from planning.serializers import PlanRequest
from recommendations.engine import Candidate, Recommendation, recommend
from risk.aggregation import RouteRisk, aggregate
from risk.assessment import Assessment, assess
from risk.levels import Risk, risk_name
from routing.checkpoints import Checkpoint, build_checkpoints
from routing.geo import haversine_miles, simplify_indices
from routing.geocoding import get_geocoder, resolve
from routing.service import MAX_ROUTES, find_routes, get_routing_provider
from routing.types import Place, Route
from weather.service import ForecastSet, WeatherService

SLIDER_HOURS = 48
PAST_GRACE = timedelta(hours=1)
SAME_PLACE_MILES = 0.5
MAP_TOLERANCE_DEG = 0.0008  # about 90 m; the full geometry is used for every calculation


@dataclass(frozen=True)
class EvaluatedRoute:
    id: str
    label: str
    route: Route
    checkpoints: list[Checkpoint]
    assessments: list[Assessment]
    risk: RouteRisk


def plan_trip(request: PlanRequest, weather: WeatherService | None = None) -> dict[str, Any]:
    weather = weather or WeatherService()
    origin = _place(request.origin, "origin")
    destination = _place(request.destination, "destination")
    if haversine_miles(origin.point, destination.point) < SAME_PLACE_MILES:
        message = "Destination must be different from the origin."
        raise InvalidInput(message, fields={"destination": message})

    departure = resolve_departure(request.departure, origin.timezone)
    if departure < datetime.now(timezone.utc) - PAST_GRACE:
        message = f"Departure is in the past (times are local to {origin.label})."
        raise InvalidInput(message, fields={"departure_datetime": message})

    routes = find_routes(origin, destination)
    sampled = [build_checkpoints(route, departure, request.interval_miles) for route in routes]

    # One load covers both the arrival-time assessment and the 0-48 h slider.
    last_eta = max(checkpoints[-1].eta for checkpoints in sampled)
    forecast = weather.load(
        [checkpoint.point for checkpoints in sampled for checkpoint in checkpoints],
        departure,
        max(last_eta, departure + timedelta(hours=SLIDER_HOURS)),
    )

    evaluated = [
        _evaluate(index, route, checkpoints, forecast, request.load_lb)
        for index, (route, checkpoints) in enumerate(zip(routes, sampled, strict=True))
    ]
    recommendation = recommend([_candidate(item) for item in evaluated])
    payloads = [_route_payload(item, forecast, recommendation) for item in evaluated]

    with transaction.atomic():
        PlannedRoute.delete_expired()
        PlannedRoute.objects.bulk_create(
            PlannedRoute(
                id=item.id,
                route=payload,
                forecast=_corridor_forecast(item, forecast, departure, request.load_lb),
            )
            for item, payload in zip(evaluated, payloads, strict=True)
        )

    payloads.sort(key=lambda payload: payload["rank"])
    return {
        "origin": place_payload(origin),
        "destination": place_payload(destination),
        "departure": {
            "utc": _utc(departure),
            "local": local_iso(departure, origin.timezone),
            "timezone": origin.timezone,
        },
        "load_weight_lb": request.load_lb,
        "sampling_interval_miles": request.interval_miles,
        "routes": payloads,
        "recommendation": {
            "status": recommendation.status,
            "route_id": recommendation.route_id,
            "headline": recommendation.headline,
            "explanation": recommendation.explanation,
        },
        "notices": [*_route_notices(routes), *forecast.issues],
        "providers": {
            "routing": get_routing_provider().name,
            "geocoding": get_geocoder().name,
            "weather": weather.provider.name,
        },
    }


def place_payload(place: Place) -> dict[str, Any]:
    return {
        "label": place.label,
        "latitude": place.lat,
        "longitude": place.lon,
        "timezone": place.timezone,
    }


# -- steps -----------------------------------------------------------------------------------


def _place(value: str | Place, field: str) -> Place:
    return value if isinstance(value, Place) else resolve(value, field)


def _evaluate(
    index: int,
    route: Route,
    checkpoints: list[Checkpoint],
    forecast: ForecastSet,
    load_lb: float,
) -> EvaluatedRoute:
    assessments = [
        assess(forecast.at(checkpoint.point, checkpoint.eta.timestamp())[0], load_lb)
        for checkpoint in checkpoints
    ]
    risk = aggregate([c.mile for c in checkpoints], [a.load_adjusted for a in assessments])
    label = f"Route {chr(ord('A') + index)}"
    return EvaluatedRoute(str(uuid.uuid4()), label, route, checkpoints, assessments, risk)


def _candidate(item: EvaluatedRoute) -> Candidate:
    return Candidate(
        id=item.id,
        label=item.label,
        severe_miles=item.risk.miles[Risk.SEVERE],
        high_miles=item.risk.miles[Risk.HIGH],
        average_risk=item.risk.average_score,
        duration_seconds=item.route.duration_seconds,
        total_miles=item.risk.total_miles,
        unavailable_miles=item.risk.unavailable_miles,
        no_travel_miles=item.risk.miles[Risk.NO_TRAVEL],
        has_no_travel=item.risk.has_no_travel,
    )


def _route_notices(routes: list[Route]) -> list[str]:
    notices = []
    if len(routes) < MAX_ROUTES:
        count = "Only one route is" if len(routes) == 1 else f"Only {len(routes)} routes are"
        notices.append(
            f"{count} available for this trip. The routing service found no other route that is "
            "different enough."
        )
    if any(route.time_profile == "distance_proportional" for route in routes):
        notices.append(
            "The routing service gave no segment timing for some routes, so their arrival times "
            "assume a constant average speed."
        )
    return notices


# -- payloads --------------------------------------------------------------------------------


def _utc(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def safety_status(risk: RouteRisk, complete: bool) -> str:
    """Worst news first. "clear" needs a complete forecast with nothing above Moderate."""
    if risk.has_no_travel:
        return "no_travel"
    if risk.worst is Risk.SEVERE:
        return "severe"
    if risk.worst is Risk.HIGH:
        return "caution"
    return "clear" if complete else "uncertain"


def _route_payload(
    item: EvaluatedRoute, forecast: ForecastSet, recommendation: Recommendation
) -> dict[str, Any]:
    route, risk = item.route, item.risk
    ranked = next(entry for entry in recommendation.ranking if entry.id == item.id)
    complete = all(assessment.complete for assessment in item.assessments)
    kept = simplify_indices(route.points, MAP_TOLERANCE_DEG)
    checkpoints = [
        _checkpoint_payload(item, position, forecast) for position in range(len(item.checkpoints))
    ]
    return {
        "id": item.id,
        "label": item.label,
        "summary": route.summary,
        "via": route.via,
        "source": route.source,
        "time_profile": route.time_profile,
        "distance_miles": round(route.distance_miles, 1),
        "duration_seconds": round(route.duration_seconds),
        "arrival": {key: checkpoints[-1][key] for key in ("eta_utc", "eta_local", "timezone")},
        "geometry": [[round(v, 5) for v in route.points[i]] for i in kept],
        "geometry_miles": [round(route.miles[i], 2) for i in kept],
        "checkpoint_count": len(checkpoints),
        "checkpoints": checkpoints,
        "risk_miles": {level.name: round(miles, 1) for level, miles in risk.miles.items()},
        "unavailable_miles": round(risk.unavailable_miles, 1),
        "average_risk": None if risk.average_score is None else round(risk.average_score, 2),
        "worst_risk": risk_name(risk.worst),
        "safety_status": safety_status(risk, complete),
        "forecast_complete": complete,
        "forecast_stale": any(forecast.is_stale(c.point) for c in item.checkpoints),
        "rank": ranked.rank,
        "is_recommended": recommendation.route_id == item.id,
        "ranking_reason": ranked.reason,
    }


def _checkpoint_payload(
    item: EvaluatedRoute, position: int, forecast: ForecastSet
) -> dict[str, Any]:
    checkpoint, assessment = item.checkpoints[position], item.assessments[position]
    values, hour = forecast.at(checkpoint.point, checkpoint.eta.timestamp())
    lat, lon = checkpoint.point
    zone_name = timezone_name_at(lat, lon)
    forecast_time = datetime.fromtimestamp(hour, timezone.utc)
    return {
        "id": f"{item.id}:{position}",
        "route_id": item.id,
        "index": position,
        "latitude": round(lat, 5),
        "longitude": round(lon, 5),
        "distance_miles": round(checkpoint.mile, 1),
        "eta_utc": _utc(checkpoint.eta),
        "eta_local": local_iso(checkpoint.eta, zone_name),
        "timezone": zone_name,
        "forecast_time_utc": _utc(forecast_time) if values else None,
        "forecast_time_local": local_iso(forecast_time, zone_name) if values else None,
        "forecast_offset_minutes": round((hour - checkpoint.eta.timestamp()) / 60)
        if values
        else None,
        "forecast_status": _forecast_status(values is not None, assessment, forecast, checkpoint),
        "wind_mph": values.wind_mph if values else None,
        "rain_in_hr": values.rain_in_hr if values else None,
        "snow_in_hr": values.snow_in_hr if values else None,
        "wind_risk": risk_name(assessment.wind),
        "rain_risk": risk_name(assessment.rain),
        "snow_risk": risk_name(assessment.snow),
        "weather_risk": risk_name(assessment.weather),
        "load_adjusted_risk": risk_name(assessment.load_adjusted),
        "load_rule": assessment.load_rule,
    }


def _forecast_status(
    available: bool, assessment: Assessment, forecast: ForecastSet, checkpoint: Checkpoint
) -> str:
    if not available:
        return "unavailable"
    if not assessment.complete:
        return "partial"
    return "stale" if forecast.is_stale(checkpoint.point) else "ok"


def _corridor_forecast(
    item: EvaluatedRoute, forecast: ForecastSet, departure: datetime, load_lb: float
) -> dict[str, Any]:
    """Weather on the whole corridor at one moment, for each hour 0-48 after departure.

    Different time basis from the checkpoints: here every point is read at the same hour. Columns
    are parallel to `points` to keep the payload small enough to load once and scrub locally.
    """
    hours = []
    for offset in range(SLIDER_HOURS + 1):
        target = departure + timedelta(hours=offset)
        found = [forecast.at(c.point, target.timestamp()) for c in item.checkpoints]
        assessments = [assess(values, load_lb) for values, _ in found]
        hours.append(
            {
                "offset": offset,
                "target_utc": _utc(target),
                "forecast_time_utc": _utc(datetime.fromtimestamp(found[0][1], timezone.utc)),
                "available": sum(a.load_adjusted is not None for a in assessments),
                "risk": [a.load_adjusted for a in assessments],
                "shade": [a.shade for a in assessments],
                "wind_mph": [v.wind_mph if v else None for v, _ in found],
                "rain_in_hr": [v.rain_in_hr if v else None for v, _ in found],
                "snow_in_hr": [v.snow_in_hr if v else None for v, _ in found],
            }
        )
    return {
        "route_id": item.id,
        "basis": "corridor_snapshot",
        "risk_scale": {level.name: level.value for level in Risk},
        "points": [
            {
                "distance_miles": round(c.mile, 1),
                "latitude": round(c.point[0], 5),
                "longitude": round(c.point[1], 5),
            }
            for c in item.checkpoints
        ],
        "hours": hours,
    }
