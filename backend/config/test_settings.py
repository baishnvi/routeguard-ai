"""Settings for pytest: fixed values, so a developer's own .env cannot change test results."""

import os

os.environ.update(
    DEBUG="True",
    ALLOWED_HOSTS="testserver",
    ROUTING_PROVIDER="osrm",
    GEOCODING_PROVIDER="open_meteo",
    CORRIDOR_SEARCH_ENABLED="True",
    WEATHER_MAX_LOCATIONS="400",
    CORS_ALLOWED_ORIGINS="http://localhost:5173",
)

from config.settings import *  # noqa: E402, F403
