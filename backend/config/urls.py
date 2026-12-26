from django.urls import include, path, re_path

from config.frontend import api_not_found, spa_fallback

urlpatterns = [
    path("api/", include("planning.urls")),
    re_path(r"^api(/.*)?$", api_not_found),
    # WhiteNoise has already answered "/" and every built file. What is left is a page address.
    re_path(r"^(?!assets/).*$", spa_fallback),
]
