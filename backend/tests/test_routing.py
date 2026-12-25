from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from common import http
from common.errors import NoRouteFound, ProviderNotConfigured, ProviderRateLimited, ProviderTimeout
from routing import corridors, service
from routing.checkpoints import build_checkpoints, checkpoint_miles
from routing.geo import haversine_miles, simplify_indices
from routing.normalize import normalize
from routing.providers import osrm
from routing.providers.osrm import OsrmProvider
from routing.types import Place
from tests.conftest import straight_route

DEPART = datetime(2026, 12, 26, 14, tzinfo=timezone.utc)
CHICAGO = Place("Chicago", 41.8781, -87.6298, "America/Chicago")
DALLAS = Place("Dallas", 32.7767, -96.7970, "America/Chicago")


@pytest.mark.parametrize(
    ("total", "interval", "expected"),
    [
        (100, 25, [0, 25, 50, 75, 100]),  # exact multiple: no duplicate end point
        (60, 25, [0, 25, 50, 60]),
        (60, 10, [0, 10, 20, 30, 40, 50, 60]),
        (120, 50, [0, 50, 100, 120]),
        (7, 10, [0, 7]),  # shorter than one interval
    ],
)
def test_checkpoints_include_both_ends(total, interval, expected):
    assert checkpoint_miles(total, interval) == expected


def test_checkpoints_lie_on_the_road_not_on_a_straight_line():
    route = straight_route(miles=100, bend=1.0)
    middle = build_checkpoints(route, DEPART, 50)[1]
    assert middle.mile == 50
    assert middle.point[0] == pytest.approx(41.0)  # 40.0 if it ignored the bend


def test_checkpoint_ends_match_the_geometry():
    route = straight_route(miles=60)
    checkpoints = build_checkpoints(route, DEPART, 25)
    assert checkpoints[0].point == route.points[0]
    assert checkpoints[-1].point == route.points[-1]


def test_eta_follows_the_travel_time_profile():
    # First half of the road takes 3 h, second half 1 h.
    route = replace(
        straight_route(miles=100), points=[(40, -90), (40, -89), (40, -88)],
        miles=[0, 50, 100], seconds=[0, 3 * 3600, 4 * 3600],
    )  # fmt: skip
    etas = [c.eta - DEPART for c in build_checkpoints(route, DEPART, 25)]
    assert etas == [timedelta(hours=h) for h in (0, 1.5, 3, 3.5, 4)]


def test_normalize_real_osrm_route(load_fixture):
    raw = load_fixture("osrm_chicago.json")["routes"][0]
    route = normalize(raw)
    assert len(route.points) == len(raw["legs"][0]["annotation"]["distance"]) + 1
    assert route.points[0] == pytest.approx((41.8781, -87.629771), abs=1e-5)
    assert route.points[-1] == pytest.approx((41.879996, -87.635291), abs=1e-5)
    assert route.distance_miles == pytest.approx(752.2 / 1609.344)
    assert route.duration_seconds == pytest.approx(76.1)
    assert route.miles == sorted(route.miles)
    assert route.time_profile == "provider_segments"
    assert route.summary == "US 66 Hist"


def test_normalize_without_segment_times_is_proportional_and_says_so(load_fixture):
    raw = load_fixture("osrm_chicago.json")["routes"][0]
    del raw["legs"][0]["annotation"]
    route = normalize(raw)
    assert route.time_profile == "distance_proportional"
    _, seconds = route.locate(route.distance_miles / 2)
    assert seconds == pytest.approx(76.1 / 2)


def test_simplify_keeps_ends_and_corners():
    points = [(0, 0), (0, 1), (0, 2), (1, 2), (2, 2)]
    assert simplify_indices(points, 0.01) == [0, 2, 4]


def test_haversine_known_distance():
    assert haversine_miles(CHICAGO.point, DALLAS.point) == pytest.approx(803, abs=5)


# -- provider behaviour ------------------------------------------------------------------------


def test_osrm_no_route(monkeypatch):
    monkeypatch.setattr(osrm, "get_json", lambda *a, **k: (400, {"code": "NoRoute"}))
    with pytest.raises(NoRouteFound):
        OsrmProvider().directions([CHICAGO.point, DALLAS.point], alternatives=True)


def test_mapbox_without_token_is_a_clear_configuration_error(settings):
    settings.ROUTING_PROVIDER = "mapbox"
    settings.MAPBOX_ACCESS_TOKEN = ""
    with pytest.raises(ProviderNotConfigured, match="MAPBOX_ACCESS_TOKEN"):
        service.find_routes(CHICAGO, DALLAS)


class FakeResponse:
    def __init__(self, status_code, body=None):
        self.status_code, self.body = status_code, body

    def json(self):
        return self.body


def test_http_retries_a_server_error_once(monkeypatch):
    replies = [FakeResponse(503), FakeResponse(200, {"ok": True})]
    monkeypatch.setattr(http, "RETRY_DELAY_SECONDS", 0)
    monkeypatch.setattr(http.requests, "get", lambda *a, **k: replies.pop(0))
    assert http.get_json("test", "https://x", {}) == (200, {"ok": True})


def test_http_rate_limit_and_timeout(monkeypatch):
    monkeypatch.setattr(http, "RETRY_DELAY_SECONDS", 0)
    monkeypatch.setattr(http.requests, "get", lambda *a, **k: FakeResponse(429))
    with pytest.raises(ProviderRateLimited):
        http.get_json("test", "https://x", {})

    def time_out(*args, **kwargs):
        raise http.requests.Timeout

    monkeypatch.setattr(http.requests, "get", time_out)
    with pytest.raises(ProviderTimeout):
        http.get_json("test", "https://x", {})


# -- corridor search ---------------------------------------------------------------------------


class FakeProvider:
    name, profile = "fake", "car"

    def __init__(self, main, through):
        self.main, self.through, self.requests = main, through, 0

    def directions(self, waypoints, *, alternatives):
        self.requests += 1
        return self.main if len(waypoints) == 2 else [self.through(waypoints)]


def line(waypoints, hours):
    """A road made of straight legs between the way points."""
    points = [
        tuple(a + (b - a) * i / 200 for a, b in zip(start, end, strict=True))
        for start, end in zip(waypoints, waypoints[1:], strict=False)
        for i in range(200)
    ] + [waypoints[-1]]
    miles = [0.0]
    for a, b in zip(points, points[1:], strict=False):
        miles.append(miles[-1] + haversine_miles(a, b))
    seconds = [hours * 3600 * mile / miles[-1] for mile in miles]
    return replace(straight_route(), points=points, miles=miles, seconds=seconds)


def use(monkeypatch, provider):
    monkeypatch.setattr(service, "get_routing_provider", lambda: provider)
    return service.find_routes(CHICAGO, DALLAS)


def test_corridor_search_fills_up_to_three_labelled_routes(monkeypatch):
    direct = line([CHICAGO.point, DALLAS.point], 17)
    provider = FakeProvider([direct], lambda waypoints: line(waypoints, 18))
    routes = use(monkeypatch, provider)
    assert len(routes) == 3
    assert [r.source for r in routes] == ["provider_alternative"] + ["corridor_search"] * 2
    assert all(r.via for r in routes[1:])
    assert corridors.shared_fraction(routes[2], routes[1]) < corridors.MAX_SHARED_ROAD


def test_fewer_routes_are_returned_when_candidates_repeat_the_same_road(monkeypatch):
    direct = line([CHICAGO.point, DALLAS.point], 17)
    provider = FakeProvider([direct], lambda waypoints: direct)
    assert len(use(monkeypatch, provider)) == 1
    assert provider.requests == 1 + corridors.MAX_REQUESTS  # bounded


def test_slow_corridors_are_rejected(monkeypatch):
    direct = line([CHICAGO.point, DALLAS.point], 17)
    provider = FakeProvider([direct], lambda waypoints: line(waypoints, 30))
    assert len(use(monkeypatch, provider)) == 1


def test_corridor_search_can_be_turned_off(monkeypatch, settings):
    settings.CORRIDOR_SEARCH_ENABLED = False
    provider = FakeProvider([line([CHICAGO.point, DALLAS.point], 17)], None)
    assert len(use(monkeypatch, provider)) == 1
    assert provider.requests == 1


def test_short_trips_have_no_hubs():
    assert corridors.rank_hubs((41.88, -87.63), (41.6, -87.3), []) == []
