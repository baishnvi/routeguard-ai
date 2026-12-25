from datetime import datetime, timedelta, timezone

import pytest
from rest_framework.test import APIClient

from common.errors import InvalidInput
from common.timezones import resolve_departure
from planning import service, views
from tests.conftest import CALM, FakeWeather, straight_route
from weather.service import WeatherService
from weather.types import WeatherValues

pytestmark = pytest.mark.django_db

ORIGIN = {"label": "Start", "latitude": 40.0, "longitude": -90.0}
DESTINATION = {"label": "End", "latitude": 40.0, "longitude": -87.0}


@pytest.fixture
def world(monkeypatch):
    """Replace the network with fixed routes and controllable weather."""

    class World:
        routes = [straight_route(miles=110, hours=2), straight_route(miles=120, hours=3, lat=41)]
        weather = FakeWeather()

    monkeypatch.setattr(service, "find_routes", lambda origin, destination: World.routes)
    monkeypatch.setattr(service, "WeatherService", lambda: WeatherService(World.weather))
    monkeypatch.setattr(views.PlanView, "throttle_classes", [])
    return World


@pytest.fixture
def body(tomorrow):
    return {
        "origin": ORIGIN,
        "destination": DESTINATION,
        "departure_datetime": tomorrow.isoformat(),
        "load_weight_lb": 42_000,
        "sampling_interval_miles": 25,
    }


def post(body):
    return APIClient().post("/api/routes/plan/", body, format="json")


def test_health():
    response = APIClient().get("/api/health/")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_health_reports_a_missing_key(settings):
    settings.ROUTING_PROVIDER, settings.MAPBOX_ACCESS_TOKEN = "mapbox", ""
    data = APIClient().get("/api/health/").json()
    assert data["status"] == "misconfigured"
    assert "MAPBOX_ACCESS_TOKEN" in data["problems"][0]


def test_plan_returns_a_complete_result(world, body):
    response = post(body)
    assert response.status_code == 200
    data = response.json()
    best = data["routes"][0]
    assert data["recommendation"]["route_id"] == best["id"]
    assert (best["label"], best["rank"], best["is_recommended"]) == ("Route A", 1, True)
    assert best["safety_status"] == "clear"
    assert [c["distance_miles"] for c in best["checkpoints"]] == [0, 25, 50, 75, 100, 110]
    assert sum(best["risk_miles"].values()) == pytest.approx(110)
    assert len(best["geometry"]) == len(best["geometry_miles"])
    assert "Only 2 routes" in data["notices"][0]


@pytest.mark.parametrize(("interval", "count"), [(10, 12), (25, 6), (50, 4)])
def test_sampling_intervals(world, body, interval, count):
    best = post({**body, "sampling_interval_miles": interval}).json()["routes"][0]
    assert best["checkpoint_count"] == count


def test_weather_is_read_at_arrival_time_not_departure(world, body, tomorrow):
    """A storm that starts one hour after departure hits only checkpoints reached after it."""
    storm = (tomorrow + timedelta(hours=1)).timestamp()
    world.weather.conditions = lambda point, epoch: (
        WeatherValues(40, 0, 0) if epoch >= storm else CALM
    )
    world.routes = [straight_route(miles=100, hours=4)]
    checkpoints = post(body).json()["routes"][0]["checkpoints"]
    assert [c["load_adjusted_risk"] for c in checkpoints] == ["LOW"] + ["SEVERE"] * 4
    assert [c["weather_risk"] for c in checkpoints] == ["LOW"] + ["HIGH"] * 4
    assert checkpoints[1]["eta_utc"].endswith("13:00:00Z")
    assert checkpoints[1]["forecast_time_utc"] == checkpoints[1]["eta_utc"]


def test_slider_reads_every_point_at_the_same_hour(world, body, tomorrow):
    storm = (tomorrow + timedelta(hours=30)).timestamp()
    world.weather.conditions = lambda point, epoch: (
        WeatherValues(60, 0, 0) if epoch >= storm else CALM
    )
    route = post(body).json()["routes"][0]
    assert route["safety_status"] == "clear"  # arrival-time view is unaffected
    forecast = APIClient().get(f"/api/routes/{route['id']}/forecast/").json()
    assert [hour["offset"] for hour in forecast["hours"]] == list(range(49))
    assert set(forecast["hours"][29]["risk"]) == {1}
    assert set(forecast["hours"][30]["risk"]) == {5}


def test_every_route_no_travel_gives_no_recommendation(world, body):
    world.weather.conditions = lambda point, epoch: WeatherValues(60, 0, 0)
    data = post(body).json()
    assert data["recommendation"]["status"] == "no_safe_route"
    assert data["recommendation"]["route_id"] is None
    assert all(route["safety_status"] == "no_travel" for route in data["routes"])


def test_safer_slower_route_is_recommended(world, body):
    world.weather.conditions = lambda point, epoch: (
        WeatherValues(60, 0, 0) if point[0] < 40.5 else CALM
    )
    data = post(body).json()
    assert data["routes"][0]["label"] == "Route B"
    assert data["routes"][1]["ranking_reason"].startswith("Unsafe")


def test_departure_outside_the_forecast_is_disclosed(world, body):
    world.weather = FakeWeather(horizon=datetime.now(timezone.utc).date())
    body["departure_datetime"] = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()
    data = post(body).json()
    route = data["routes"][0]
    assert data["recommendation"]["status"] == "insufficient_forecast"
    assert route["safety_status"] == "uncertain"
    assert route["unavailable_miles"] == route["distance_miles"]
    assert route["risk_miles"]["LOW"] == 0
    assert route["checkpoints"][0]["forecast_status"] == "unavailable"


def test_detail_endpoints(world, body):
    route = post(body).json()["routes"][0]
    client, base = APIClient(), f"/api/routes/{route['id']}/"
    assert client.get(base).json() == route
    assert client.get(base + "checkpoints/").json()["checkpoints"] == route["checkpoints"]
    assert [h["offset"] for h in client.get(base + "forecast/?hour=48").json()["hours"]] == [48]
    assert client.get(base + "forecast/?hour=49").status_code == 400


def test_unknown_route_is_404():
    response = APIClient().get("/api/routes/00000000-0000-0000-0000-000000000000/")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "route_not_found"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("origin", ""), ("origin", None), ("origin", {"latitude": 100, "longitude": 0}),
        ("destination", {"label": "x"}),
        ("departure_datetime", "soon"), ("departure_datetime", "2026-13-40T10:00"),
        ("load_weight_lb", 0), ("load_weight_lb", -5), ("load_weight_lb", "heavy"),
        ("load_weight_lb", "nan"),
        ("sampling_interval_miles", 30),
    ],
)  # fmt: skip
def test_invalid_input_names_the_field(world, body, field, value):
    response = post({**body, field: value})
    assert response.status_code == 400
    assert field in response.json()["error"]["fields"]


@pytest.mark.parametrize("field", ["origin", "destination", "departure_datetime", "load_weight_lb"])
def test_missing_field(world, body, field):
    del body[field]
    assert field in post(body).json()["error"]["fields"]


def test_same_place_and_past_departure(world, body):
    response = post({**body, "destination": ORIGIN})
    assert "destination" in response.json()["error"]["fields"]
    response = post({**body, "departure_datetime": "2020-01-01T08:00"})
    assert "departure_datetime" in response.json()["error"]["fields"]


def test_unexpected_errors_do_not_leak_details(monkeypatch, body):
    def explode(request):
        raise RuntimeError("secret detail")

    monkeypatch.setattr(views, "plan_trip", explode)
    response = post(body)
    assert response.status_code == 500
    assert "secret" not in response.content.decode()


def test_departure_without_offset_is_local_to_the_origin():
    chicago = resolve_departure(datetime(2026, 12, 26, 8), "America/Chicago")
    assert chicago == datetime(2026, 12, 26, 14, tzinfo=timezone.utc)
    with pytest.raises(InvalidInput):  # skipped by the change to daylight-saving time
        resolve_departure(datetime(2027, 3, 14, 2, 30), "America/Chicago")
