"""Place search. `search` feeds autocomplete; `resolve` turns typed text into one place."""

from __future__ import annotations

from typing import Any, Protocol

from django.conf import settings
from django.core.cache import cache

from common.errors import LocationNotFound, ProviderError, ProviderNotConfigured
from common.http import get_json
from common.timezones import timezone_name_at
from routing.types import Place

CACHE_SECONDS = 24 * 60 * 60
MIN_QUERY_LENGTH = 2

US_STATES = dict(
    pair.split(":")
    for pair in (
        "al:alabama ak:alaska az:arizona ar:arkansas ca:california co:colorado ct:connecticut "
        "de:delaware dc:district_of_columbia fl:florida ga:georgia hi:hawaii id:idaho il:illinois "
        "in:indiana ia:iowa ks:kansas ky:kentucky la:louisiana me:maine md:maryland "
        "ma:massachusetts mi:michigan mn:minnesota ms:mississippi mo:missouri mt:montana "
        "ne:nebraska nv:nevada nh:new_hampshire nj:new_jersey nm:new_mexico ny:new_york "
        "nc:north_carolina nd:north_dakota oh:ohio ok:oklahoma or:oregon pa:pennsylvania "
        "ri:rhode_island sc:south_carolina sd:south_dakota tn:tennessee tx:texas ut:utah "
        "vt:vermont va:virginia wa:washington wv:west_virginia wi:wisconsin wy:wyoming"
    ).split()
)


class Geocoder(Protocol):
    name: str

    def search(self, query: str, limit: int) -> list[Place]: ...


class OpenMeteoGeocoder:
    """Cities, towns and postal codes; no key. It matches place names only, so a qualifier such as
    the "IL" in "Chicago, IL" is removed from the query and used to filter the results."""

    name = "Open-Meteo Geocoding (GeoNames)"

    def search(self, query: str, limit: int) -> list[Place]:
        name, _, rest = query.partition(",")
        qualifiers = [part.strip().lower() for part in rest.split(",") if part.strip()]
        status, body = get_json(
            "location search",
            f"{settings.GEOCODING_BASE_URL}/search",
            {
                "name": name.strip(),
                "count": 50 if qualifiers else limit,
                "language": "en",
                "format": "json",
            },
        )
        if status != 200 or not isinstance(body, dict):
            raise ProviderError("The location search service returned an error.")
        results = [r for r in body.get("results", []) if self._matches(r, qualifiers)]
        return [self._to_place(result) for result in results[:limit]]

    @staticmethod
    def _matches(result: dict[str, Any], qualifiers: list[str]) -> bool:
        areas = [
            str(result.get(key, "")).lower()
            for key in ("admin1", "admin2", "country", "country_code")
        ]
        if result.get("country_code") == "US":
            areas.append("usa")
        for qualifier in qualifiers:
            wanted = qualifier
            if result.get("country_code") == "US":
                wanted = US_STATES.get(qualifier, qualifier).replace("_", " ")
            if not any(area and area.startswith(wanted) for area in areas):
                return False
        return True

    @staticmethod
    def _to_place(result: dict[str, Any]) -> Place:
        parts = [result["name"], result.get("admin1"), result.get("country")]
        lat, lon = float(result["latitude"]), float(result["longitude"])
        return Place(
            label=", ".join(dict.fromkeys(part for part in parts if part)),
            lat=lat,
            lon=lon,
            timezone=result.get("timezone") or timezone_name_at(lat, lon),
        )


class MapboxGeocoder:
    """Street addresses as well as cities (https://docs.mapbox.com/api/search/geocoding/)."""

    name = "Mapbox Geocoding"

    def search(self, query: str, limit: int) -> list[Place]:
        help_text = (
            "Mapbox geocoding is selected but MAPBOX_ACCESS_TOKEN is not set or was rejected. "
            "Add a token to .env, or set GEOCODING_PROVIDER=open_meteo."
        )
        if not settings.MAPBOX_ACCESS_TOKEN:
            raise ProviderNotConfigured(help_text)
        status, body = get_json(
            "location search",
            f"{settings.MAPBOX_BASE_URL}/search/geocode/v6/forward",
            {
                "q": query,
                "limit": min(limit, 10),
                "autocomplete": "true",
                "access_token": settings.MAPBOX_ACCESS_TOKEN,
            },
        )
        if status in (401, 403):
            raise ProviderNotConfigured(help_text)
        if status != 200 or not isinstance(body, dict):
            raise ProviderError("The location search service returned an error.")
        return [self._to_place(feature) for feature in body.get("features", [])]

    @staticmethod
    def _to_place(feature: dict[str, Any]) -> Place:
        properties = feature["properties"]
        lon, lat = feature["geometry"]["coordinates"]
        label = properties.get("full_address") or ", ".join(
            filter(None, [properties.get("name"), properties.get("place_formatted")])
        )
        return Place(label, float(lat), float(lon), timezone_name_at(lat, lon))


GEOCODERS: dict[str, type[Geocoder]] = {"open_meteo": OpenMeteoGeocoder, "mapbox": MapboxGeocoder}


def get_geocoder() -> Geocoder:
    try:
        return GEOCODERS[settings.GEOCODING_PROVIDER]()
    except KeyError:
        raise ProviderNotConfigured(
            f"GEOCODING_PROVIDER must be one of: {', '.join(GEOCODERS)}."
        ) from None


def search(query: str, limit: int = 6) -> list[Place]:
    query = " ".join(query.split())
    if len(query) < MIN_QUERY_LENGTH:
        return []
    key = "geocode:" + f"{settings.GEOCODING_PROVIDER}:{limit}:{query.lower()}".encode().hex()
    cached = cache.get(key)
    if cached is None:
        cached = get_geocoder().search(query, limit)
        cache.set(key, cached, CACHE_SECONDS)
    return cached


def resolve(query: str, field: str) -> Place:
    places = search(query)
    if not places:
        message = f'No place found for "{query}". Try a city and state, or pick a suggestion.'
        raise LocationNotFound(message, fields={field: message})
    return places[0]
