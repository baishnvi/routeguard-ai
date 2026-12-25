import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from django.core.cache import cache

from routing.types import Route
from weather.types import HOUR, WeatherValues

FIXTURES = Path(__file__).parent / "fixtures"
CALM = WeatherValues(wind_mph=5.0, rain_in_hr=0.0, snow_in_hr=0.0)


@pytest.fixture(autouse=True)
def clean_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def load_fixture():
    return lambda name: json.loads((FIXTURES / name).read_text())


def straight_route(
    miles: float = 100, hours: float = 2, lat: float = 40.0, bend: float = 0.0
) -> Route:
    """A west-to-east route whose road miles and seconds are spread evenly over its points."""
    count = 101
    points = [
        (lat + bend * (1 - abs(2 * i / (count - 1) - 1)), -90 + miles / 53 * i / (count - 1))
        for i in range(count)
    ]
    return Route(
        points=points,
        miles=[miles * i / (count - 1) for i in range(count)],
        seconds=[hours * 3600 * i / (count - 1) for i in range(count)],
        summary="I 80",
        time_profile="provider_segments",
    )


class FakeWeather:
    """Weather from a function of (point, epoch). Records what was requested."""

    name = "Fake weather"
    batch_size = 50

    def __init__(self, conditions=lambda point, epoch: CALM, horizon: date | None = None):
        self.conditions = conditions
        self.horizon = horizon or date(2999, 1, 1)
        self.calls: list[tuple[list, date, date]] = []

    def last_forecast_date(self) -> date:
        return self.horizon

    def fetch(self, points, start, end):
        self.calls.append((points, start, end))
        first = int(datetime(start.year, start.month, start.day, tzinfo=timezone.utc).timestamp())
        hours = range(first, first + ((end - start).days + 1) * 24 * HOUR, HOUR)
        return [{hour: self.conditions(point, hour) for hour in hours} for point in points]


@pytest.fixture
def tomorrow() -> datetime:
    return (datetime.now(timezone.utc) + timedelta(days=1)).replace(
        hour=12, minute=0, second=0, microsecond=0
    )
