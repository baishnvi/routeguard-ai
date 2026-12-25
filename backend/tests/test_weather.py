from datetime import datetime, timedelta, timezone

import pytest

from common.errors import ProviderError
from tests.conftest import CALM, FakeWeather
from weather.providers.open_meteo import parse_location
from weather.service import WeatherService, nearest_hour
from weather.types import WeatherValues
from weather.units import rain_from_precipitation, to_inches, to_mph

START = datetime(2026, 12, 26, 14, 20, tzinfo=timezone.utc)
CHICAGO = (41.88, -87.63)


def test_unit_conversions():
    assert to_mph(100, "km/h") == pytest.approx(62.1371)
    assert to_mph(10, "mp/h") == 10
    assert to_inches(1, "mm") == pytest.approx(0.0393701)
    assert to_inches(1, "cm") == pytest.approx(0.393701)
    with pytest.raises(KeyError):
        to_inches(1, "furlong")  # an unknown unit must never pass through unconverted


def test_snow_is_not_counted_again_as_rain():
    # 7 cm of snow is 10 mm of water.
    assert rain_from_precipitation(to_inches(10, "mm"), to_inches(7, "cm")) == pytest.approx(0)
    assert rain_from_precipitation(0.5, 0) == 0.5


def test_parse_real_open_meteo_response(load_fixture):
    chicago, kansas_city = map(parse_location, load_fixture("open_meteo_two_points.json"))
    assert chicago[1798243200] == WeatherValues(wind_mph=11.0, rain_in_hr=0, snow_in_hr=0)
    assert kansas_city[1798250400].wind_mph == 12.0


def test_parse_keeps_missing_values_missing(load_fixture):
    raw = load_fixture("open_meteo_two_points.json")[0]
    raw["hourly"]["wind_speed_10m"][0] = None
    raw["hourly"]["precipitation"][1] = None
    parsed = parse_location(raw)
    assert parsed[1798243200].wind_mph is None
    assert parsed[1798246800].rain_in_hr is None


@pytest.mark.parametrize(("minute", "expected"), [(0, 14), (29, 14), (30, 15), (59, 15)])
def test_nearest_hour(minute, expected):
    moment = datetime(2026, 12, 26, 14, minute, tzinfo=timezone.utc)
    assert datetime.fromtimestamp(nearest_hour(moment.timestamp()), timezone.utc).hour == expected


def test_each_time_gets_its_own_forecast_hour():
    provider = FakeWeather(lambda point, epoch: WeatherValues(epoch / 3600 % 24, 0, 0))
    forecast = WeatherService(provider).load([CHICAGO], START, START + timedelta(hours=10))
    winds = [
        forecast.at(CHICAGO, (START + timedelta(hours=h)).timestamp())[0].wind_mph for h in (0, 5)
    ]
    assert winds == [14, 19]


def test_nearby_points_share_a_request_and_results_are_cached():
    provider = FakeWeather()
    service = WeatherService(provider)
    service.load([CHICAGO, (41.881, -87.631), CHICAGO], START, START)
    service.load([CHICAGO], START, START)
    assert len(provider.calls) == 1
    assert len(provider.calls[0][0]) == 1


def test_locations_are_batched_and_capped(settings):
    settings.WEATHER_MAX_LOCATIONS = 100
    provider = FakeWeather()
    points = [(35 + i * 0.05, -90.0) for i in range(300)]
    forecast = WeatherService(provider).load(points, START, START)
    assert sum(len(call[0]) for call in provider.calls) <= 100
    assert all(len(call[0]) <= provider.batch_size for call in provider.calls)
    assert "coarser grid" in forecast.issues[0]
    assert all(forecast.at(point, START.timestamp())[0] == CALM for point in points)


def test_hours_after_the_horizon_are_missing_not_calm():
    provider = FakeWeather(horizon=START.date())
    end = START + timedelta(days=2)
    forecast = WeatherService(provider).load([CHICAGO], START, end)
    assert forecast.at(CHICAGO, START.timestamp())[0] == CALM
    assert forecast.at(CHICAGO, end.timestamp())[0] is None
    assert "Forecasts end on" in forecast.issues[0]


def test_provider_failure_leaves_weather_unavailable():
    provider = FakeWeather()
    provider.fetch = lambda *a: (_ for _ in ()).throw(ProviderError("down"))
    forecast = WeatherService(provider).load([CHICAGO], START, START)
    assert forecast.at(CHICAGO, START.timestamp())[0] is None
    assert forecast.issues == ["down"]


def test_old_cache_is_used_but_flagged_when_refresh_fails(settings):
    provider = FakeWeather()
    service = WeatherService(provider)
    service.load([CHICAGO], START, START)
    settings.WEATHER_FRESH_SECONDS = -1
    provider.fetch = lambda *a: (_ for _ in ()).throw(ProviderError("down"))
    forecast = service.load([CHICAGO], START, START)
    assert forecast.at(CHICAGO, START.timestamp())[0] == CALM
    assert forecast.is_stale(CHICAGO)
