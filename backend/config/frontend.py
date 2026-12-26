"""Pages of the React app that are not files, and a JSON 404 for unknown API addresses."""

from __future__ import annotations

from django.conf import settings
from django.http import FileResponse, HttpRequest, HttpResponseNotFound, JsonResponse
from django.http.response import HttpResponseBase
from django.views.decorators.http import require_safe


def api_not_found(request: HttpRequest, *args: object) -> JsonResponse:
    error = {"code": "not_found", "message": "No such API address.", "fields": {}}
    return JsonResponse({"error": error}, status=404)


@require_safe
def spa_fallback(request: HttpRequest) -> HttpResponseBase:
    """Return the app for any page address, so that a refresh or a shared link never gives a 404."""
    index = settings.FRONTEND_DIST / "index.html"
    if not index.is_file():
        return HttpResponseNotFound(
            "The frontend is not built. For development, open http://localhost:5173 instead.",
            content_type="text/plain",
        )
    response = FileResponse(index.open("rb"), content_type="text/html; charset=utf-8")
    response["Cache-Control"] = "max-age=0, public"
    return response
