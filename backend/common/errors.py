"""Application errors and the single place they become JSON responses."""

from __future__ import annotations

import logging
from typing import Any

from rest_framework import exceptions
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)


class AppError(Exception):
    """An expected failure with a message that is safe to show to a user."""

    status = 500
    code = "error"

    def __init__(self, message: str, *, fields: dict[str, str] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.fields = fields or {}


class InvalidInput(AppError):
    status, code = 400, "invalid_input"


class LocationNotFound(AppError):
    status, code = 422, "location_not_found"


class NoRouteFound(AppError):
    status, code = 422, "no_route"


class RouteExpired(AppError):
    status, code = 404, "route_not_found"


class ProviderNotConfigured(AppError):
    status, code = 503, "provider_not_configured"


class ProviderRateLimited(AppError):
    status, code = 503, "provider_rate_limited"


class ProviderTimeout(AppError):
    status, code = 504, "provider_timeout"


class ProviderError(AppError):
    status, code = 502, "provider_error"


def _body(code: str, message: str, fields: dict[str, str] | None = None) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "fields": fields or {}}}


def _first_message(detail: Any) -> str:
    while isinstance(detail, (list, dict)) and detail:
        detail = next(iter(detail.values())) if isinstance(detail, dict) else detail[0]
    return str(detail)


def api_exception_handler(exc: Exception, context: dict[str, Any]) -> Response:
    if isinstance(exc, AppError):
        return Response(_body(exc.code, exc.message, exc.fields), status=exc.status)

    response = exception_handler(exc, context)
    if response is None:
        logger.exception("Unhandled error in %s", context.get("view"))
        return Response(
            _body("server_error", "Something went wrong on the server. Try again."), status=500
        )
    if isinstance(exc, exceptions.ValidationError) and isinstance(exc.detail, dict):
        fields = {name: _first_message(detail) for name, detail in exc.detail.items()}
        response.data = _body("invalid_input", "Check the highlighted fields.", fields)
    elif isinstance(exc, exceptions.Throttled):
        wait = int(exc.wait or 60)
        response.data = _body(
            "too_many_requests", f"Too many requests. Try again in {wait} seconds."
        )
    else:
        code = getattr(exc, "default_code", "error")
        response.data = _body(code, _first_message(response.data))
    return response
