import pytest

from common.errors import LocationNotFound
from routing import geocoding

RESULTS = [
    {"name": "Springfield", "admin1": "Missouri", "country": "United States", "country_code": "US",
     "latitude": 37.2, "longitude": -93.3, "timezone": "America/Chicago"},
    {"name": "Springfield", "admin1": "Illinois", "country": "United States", "country_code": "US",
     "latitude": 39.8, "longitude": -89.6, "timezone": "America/Chicago"},
]  # fmt: skip


@pytest.fixture
def requests_made(monkeypatch):
    made = []

    def fake(service, url, params):
        made.append(params)
        return 200, ({"results": RESULTS} if params["name"] == "Springfield" else {})

    monkeypatch.setattr(geocoding, "get_json", fake)
    return made


@pytest.mark.parametrize(
    "query",
    ["Springfield, IL", "Springfield, Illinois", "springfield".title() + ", il, USA",
     "Springfield, Illinois, United States"],
)  # fmt: skip
def test_state_qualifier_selects_the_right_city(requests_made, query):
    assert geocoding.resolve(query, "origin").label == "Springfield, Illinois, United States"


def test_unknown_place_names_the_field(requests_made):
    with pytest.raises(LocationNotFound) as error:
        geocoding.resolve("Nowhereville", "origin")
    assert "origin" in error.value.fields


def test_searches_are_cached_and_short_ones_skipped(requests_made):
    geocoding.search("Springfield")
    geocoding.search(" springfield ")
    geocoding.search("S")
    assert len(requests_made) == 1
