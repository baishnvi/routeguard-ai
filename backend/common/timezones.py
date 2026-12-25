"""Timezone lookup and wall-clock interpretation."""

from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from tzfpy import get_tz

from common.errors import InvalidInput


def timezone_name_at(lat: float, lon: float) -> str:
    return get_tz(lon, lat) or "UTC"


def zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def resolve_departure(value: datetime, origin_timezone: str) -> datetime:
    """Return the departure as an aware UTC datetime.

    A value with an offset is already unambiguous. A value without one is wall-clock time at the
    origin, which is how a dispatcher states a departure. A wall time skipped by a daylight-saving
    change is rejected rather than moved to a different time without telling the user.
    """
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc)
    utc = value.replace(tzinfo=zone(origin_timezone)).astimezone(timezone.utc)
    if utc.astimezone(zone(origin_timezone)).replace(tzinfo=None) != value:
        message = "That time does not exist at the origin because clocks change then."
        raise InvalidInput(message, fields={"departure_datetime": message})
    return utc


def local_iso(moment: datetime, timezone_name: str) -> str:
    return moment.astimezone(zone(timezone_name)).isoformat(timespec="minutes")
