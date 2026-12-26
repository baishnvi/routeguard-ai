"""Django settings. Every deploy-specific value comes from environment variables.

A single `.env` at the repository root is read by both Django and Vite.
"""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR.parent / ".env")


def env(name: str, default: str = "") -> str:
    """Treat an empty variable (`NAME=`) the same as an unset one."""
    return os.environ.get(name, "").strip() or default


def env_bool(name: str, default: bool) -> bool:
    return env(name, str(default)).lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in env(name, default).split(",") if item.strip()]


# --- Core -------------------------------------------------------------------
DEBUG = env_bool("DEBUG", False)
SECRET_KEY = env("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured("DJANGO_SECRET_KEY is required when DEBUG is off.")
    SECRET_KEY = "local-development-only"

ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "localhost,127.0.0.1")
if render_host := env("RENDER_EXTERNAL_HOSTNAME"):  # set automatically by Render
    ALLOWED_HOSTS.append(render_host)

INSTALLED_APPS = ["corsheaders", "rest_framework", "planning"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.gzip.GZipMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
TIME_ZONE = "UTC"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": env("SQLITE_PATH", str(BASE_DIR / "db.sqlite3")),
        "OPTIONS": {"timeout": 20},
    }
}
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "OPTIONS": {"MAX_ENTRIES": 10_000},
    }
}

# --- Frontend ---------------------------------------------------------------
# In production Django serves the built React app itself, so page and API share one origin.
# Locally the folder may not exist: Vite serves the page on port 5173 instead.
FRONTEND_DIST = BASE_DIR.parent / "frontend" / "dist"
WHITENOISE_ROOT = FRONTEND_DIST if FRONTEND_DIST.is_dir() else None
WHITENOISE_INDEX_FILE = True  # "/" is index.html
WHITENOISE_MAX_AGE = 0  # always revalidate index.html, so a new deploy shows at once
# Vite puts a content hash in every file name under /assets/, so those can be cached for good.
WHITENOISE_IMMUTABLE_FILE_TEST = r"^/assets/.+-[\w-]{8}\.\w+$"

# --- HTTP / security --------------------------------------------------------
# Only the Vite dev server is another origin. Production needs no CORS origins.
CORS_ALLOWED_ORIGINS = env_list(
    "CORS_ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173" if DEBUG else ""
)
# Django's default ("same-origin") hides the Referer header from OpenStreetMap's tile servers,
# whose usage policy requires it. This is the browsers' own default.
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", True)
    SECURE_REDIRECT_EXEMPT = [r"^api/health/$"]  # the platform probes this over plain HTTP
    SECURE_HSTS_SECONDS = 3600

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": [],
    "UNAUTHENTICATED_USER": None,
    "EXCEPTION_HANDLER": "common.errors.api_exception_handler",
    "DEFAULT_THROTTLE_RATES": {
        "plan": env("PLAN_THROTTLE_RATE", "20/min"),
        "geocode": env("GEOCODE_THROTTLE_RATE", "120/min"),
    },
}

# --- External providers -----------------------------------------------------
HTTP_TIMEOUT_SECONDS = float(env("HTTP_TIMEOUT_SECONDS", "20"))
HTTP_USER_AGENT = "weather-aware-truck-routing/1.0"

MAPBOX_ACCESS_TOKEN = env("MAPBOX_ACCESS_TOKEN")
MAPBOX_BASE_URL = env("MAPBOX_BASE_URL", "https://api.mapbox.com")

ROUTING_PROVIDER = env("ROUTING_PROVIDER", "osrm").lower()  # osrm | mapbox
OSRM_BASE_URL = env("OSRM_BASE_URL", "https://router.project-osrm.org")
CORRIDOR_SEARCH_ENABLED = env_bool("CORRIDOR_SEARCH_ENABLED", True)
ROUTE_CACHE_SECONDS = 60 * 60

GEOCODING_PROVIDER = env("GEOCODING_PROVIDER", "open_meteo").lower()  # open_meteo | mapbox
GEOCODING_BASE_URL = env("GEOCODING_BASE_URL", "https://geocoding-api.open-meteo.com/v1")

WEATHER_API_BASE_URL = env("WEATHER_API_BASE_URL", "https://api.open-meteo.com/v1")
WEATHER_API_KEY = env("WEATHER_API_KEY")  # only for Open-Meteo's paid plan
WEATHER_FRESH_SECONDS = 30 * 60  # reuse without refetching
WEATHER_STALE_SECONDS = 6 * 60 * 60  # may be used, flagged stale, if a refresh fails
WEATHER_MAX_LOCATIONS = int(env("WEATHER_MAX_LOCATIONS", "400"))  # per plan

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
