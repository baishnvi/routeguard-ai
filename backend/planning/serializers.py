from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from math import isfinite
from typing import Any

from django.utils.dateparse import parse_datetime
from rest_framework import serializers

from common.timezones import timezone_name_at
from routing.types import Place

SAMPLING_INTERVALS = (10, 25, 50)
MAX_LOAD_LB = 1_000_000  # far above any legal load; catches typing errors


class LocationField(serializers.Field):
    """Text to geocode, or a chosen suggestion as {label, latitude, longitude}."""

    default_error_messages = {
        "blank": "Enter a location.",
        "invalid": "Enter a place name, or an object with label, latitude and longitude.",
        "range": "Latitude or longitude is out of range.",
    }

    def to_internal_value(self, data: Any) -> str | Place:
        if isinstance(data, str):
            text = data.strip()
            if not text:
                self.fail("blank")
            if len(text) > 200:
                self.fail("invalid")
            return text
        try:
            lat, lon = float(data["latitude"]), float(data["longitude"])
            label = str(data.get("label") or f"{lat:.4f}, {lon:.4f}")[:200]
        except (TypeError, KeyError, ValueError, AttributeError):
            self.fail("invalid")
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            self.fail("range")
        return Place(label, lat, lon, timezone_name_at(lat, lon))

    def to_representation(self, value: Any) -> Any:
        return value


class DepartureField(serializers.Field):
    """ISO 8601. Without an offset it means local time at the origin, so keep it naive here."""

    def to_internal_value(self, data: Any) -> datetime:
        try:
            value = parse_datetime(data)
        except (TypeError, ValueError):
            value = None
        if value is None:
            raise serializers.ValidationError("Enter a departure date and time.")
        return value

    def to_representation(self, value: Any) -> Any:
        return value


@dataclass(frozen=True)
class PlanRequest:
    origin: str | Place
    destination: str | Place
    departure: datetime
    load_lb: float
    interval_miles: int


class PlanRequestSerializer(serializers.Serializer):
    origin = LocationField()
    destination = LocationField()
    departure_datetime = DepartureField()
    load_weight_lb = serializers.FloatField()
    sampling_interval_miles = serializers.ChoiceField(
        choices=SAMPLING_INTERVALS,
        default=25,
        error_messages={"invalid_choice": "Choose 10, 25 or 50 miles."},
    )

    def validate_load_weight_lb(self, value: float) -> float:
        if not isfinite(value) or value <= 0:
            raise serializers.ValidationError("Load weight must be more than 0 lb.")
        if value > MAX_LOAD_LB:
            raise serializers.ValidationError("Load weight looks too high. Enter it in pounds.")
        return value

    def to_request(self) -> PlanRequest:
        data = self.validated_data
        return PlanRequest(
            origin=data["origin"],
            destination=data["destination"],
            departure=data["departure_datetime"],
            load_lb=data["load_weight_lb"],
            interval_miles=data["sampling_interval_miles"],
        )
