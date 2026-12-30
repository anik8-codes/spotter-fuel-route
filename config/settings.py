import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
# A fallback key is only acceptable in local debug mode.
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"] if not DEBUG else "local-dev-only"
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")

INSTALLED_APPS = ["rest_framework", "fuel"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.gzip.GZipMiddleware",
    "django.middleware.common.CommonMiddleware",
]
# OpenStreetMap blocks tile requests that carry no referrer, which is what
# Django's default "same-origin" policy produces on the map page.
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "APP_DIRS": True}]

# Stations are read-only reference data held in memory, so there is no database.
DATABASES = {}
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "UNAUTHENTICATED_USER": None,
}

# The public OSRM and Nominatim servers are for light use; point these at
# self-hosted instances for production traffic.
OSRM_URL = os.environ.get("OSRM_URL", "https://router.project-osrm.org")
NOMINATIM_URL = os.environ.get("NOMINATIM_URL", "https://nominatim.openstreetmap.org")

VEHICLE_RANGE_MILES = 500
VEHICLE_MPG = 10
# A station counts as "on the route" within this distance of it.
CORRIDOR_MILES = 10
# What a stop is "worth" in driver time. 0 gives the pure cheapest-fuel plan.
STOP_PENALTY_DOLLARS = 3.0

USE_TZ = True
