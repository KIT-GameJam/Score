"""Development settings require explicit opt-in. Compose selects production."""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
DEBUG = os.getenv("SCORE_ENV") == "development"

if DEBUG:
    SECRET_KEY = "django-insecure-local-only"
    SITE_HOST = "localhost"
    API_HOST = "api.localhost"
    ALLOWED_HOSTS = [SITE_HOST, API_HOST, "127.0.0.1"]
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
            # Wait for the writer at BEGIN instead of upgrading a read lock.
            "OPTIONS": {"transaction_mode": "IMMEDIATE"},
        }
    }
else:
    SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
    if len(SECRET_KEY) < 50 or SECRET_KEY.startswith("django-insecure-"):
        raise ImproperlyConfigured(
            "Set a random DJANGO_SECRET_KEY of at least 50 characters."
        )
    SITE_HOST = os.environ["SITE_HOST"].lower()
    API_HOST = os.environ["API_HOST"].lower()
    if SITE_HOST == API_HOST:
        raise ImproperlyConfigured("SITE_HOST and API_HOST must differ.")
    ALLOWED_HOSTS = [SITE_HOST, API_HOST]
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "HOST": "db",
            "NAME": os.environ["POSTGRES_DB"],
            "USER": os.environ["POSTGRES_USER"],
            "PASSWORD": os.environ["POSTGRES_PASSWORD"],
            "CONN_MAX_AGE": 60,
            "CONN_HEALTH_CHECKS": True,
        }
    }
    # Only Caddy publishes ports. It overwrites the forwarded protocol.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 3600
    # Limit HSTS to the two configured hosts until domain ownership and
    # HTTPS support for all subdomains have been confirmed.
    SILENCED_SYSTEM_CHECKS = ["security.W005", "security.W021"]
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    LOGGING = {
        "version": 1,
        "disable_existing_loggers": False,
        "handlers": {"console": {"class": "logging.StreamHandler"}},
        "loggers": {
            "django": {"handlers": ["console"], "level": "INFO", "propagate": False},
        },
    }
    STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
        },
    }

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "whitenoise.runserver_nostatic",
    "django.contrib.staticfiles",
    "jams",
    "moderation",
    "gateway",
]

AUTH_USER_MODEL = "jams.User"
GAME_REQUESTS_PER_MINUTE = 600
ITCH_CLIENT_ID = os.getenv("ITCH_CLIENT_ID", "").strip()
LOCAL_GAME_API = "http://api.localhost:8000/v1" if DEBUG else None

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "score.hosts.route_by_host",
    "gateway.middleware.game_requests",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "score.urls"
APPEND_SLASH = False

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    }
]

WSGI_APPLICATION = "score.wsgi.application"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation." + name}
    for name in (
        "UserAttributeSimilarityValidator",
        "MinimumLengthValidator",
        "CommonPasswordValidator",
        "NumericPasswordValidator",
    )
]
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_TZ = True
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles" if not DEBUG else None
WHITENOISE_USE_FINDERS = DEBUG
