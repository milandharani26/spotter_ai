"""Django settings.

Everything deploy-specific is read from environment variables so the same
code runs locally (zero config) and on Render/Railway.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _env_bool(name: str, default: bool) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _env_list(name: str, default: str = "") -> list[str]:
    raw = os.environ.get(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


DEBUG = _env_bool("DJANGO_DEBUG", True)
# A fixed dev key is fine: the app has no auth, sessions or signed data.
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-insecure-key")
ALLOWED_HOSTS = _env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver")

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "corsheaders",
    "rest_framework",
    "planner",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.gzip.GZipMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.environ.get("SQLITE_PATH", str(BASE_DIR / "db.sqlite3")),
    }
}

# Upstream responses (geocode, routes, weather) are cached in SQLite so the
# cache survives restarts and is shared between gunicorn workers.
UPSTREAM_CACHE_TTL_SECONDS = int(os.environ.get("UPSTREAM_CACHE_TTL_SECONDS", "3600"))
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "upstream_cache",
        "TIMEOUT": UPSTREAM_CACHE_TTL_SECONDS,
        "OPTIONS": {"MAX_ENTRIES": 20000},
    }
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = False
USE_TZ = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": [],
    "UNAUTHENTICATED_USER": None,
    "EXCEPTION_HANDLER": "planner.api.exceptions.api_exception_handler",
}

# CORS: in dev the Vite proxy makes calls same-origin. In production, list
# the frontend origin(s) explicitly.
CORS_ALLOWED_ORIGINS = _env_list("CORS_ALLOWED_ORIGINS", "http://localhost:5173")
CORS_ALLOWED_ORIGIN_REGEXES = _env_list("CORS_ALLOWED_ORIGIN_REGEXES")

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_SSL_REDIRECT = _env_bool("SECURE_SSL_REDIRECT", True)
    # The platform's health probe calls over plain HTTP inside the network.
    SECURE_REDIRECT_EXEMPT = [r"^api/health$"]
    SECURE_HSTS_SECONDS = int(os.environ.get("SECURE_HSTS_SECONDS", "3600"))

# CSRF protection guards cookie-authenticated browser sessions. This API is
# stateless JSON with no cookies, sessions or auth, so there is nothing to
# forge; the middleware is intentionally not installed.
#
# HSTS includeSubDomains/preload (W005/W021) are off on purpose: the API is
# hosted on a shared platform domain (e.g. *.onrender.com) we don't own.
SILENCED_SYSTEM_CHECKS = ["security.W003", "security.W005", "security.W021"]

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"simple": {"format": "%(levelname)s %(name)s: %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "simple"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}

# ---------------------------------------------------------------------------
# Planner tunables (business constants live in planner.domain; these are
# operational knobs).
# ---------------------------------------------------------------------------
PLANNER = {
    "GEOCODING_URL": "https://geocoding-api.open-meteo.com/v1/search",
    "OSRM_URL": os.environ.get("OSRM_URL", "https://router.project-osrm.org"),
    "WEATHER_URL": "https://api.open-meteo.com/v1/forecast",
    "FALLBACK_WEATHER_URL": "https://api.met.no/weatherapi/locationforecast/2.0/compact",
    "HTTP_TIMEOUT_SECONDS": float(os.environ.get("HTTP_TIMEOUT_SECONDS", "20")),
    "CACHE_TTL_SECONDS": UPSTREAM_CACHE_TTL_SECONDS,
}
