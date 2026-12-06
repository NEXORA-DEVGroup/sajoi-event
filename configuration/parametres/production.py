# Réglages de production (hébergement Canada, sécurité, HTTPS)
import os

from .base import *  # noqa: F401,F403

DEBUG = False

# Send request tracebacks to the hosting provider's application logs.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {
        "console": {"class": "logging.StreamHandler"},
    },
    "loggers": {
        "django.request": {
            "handlers": ["console"],
            "level": "ERROR",
            "propagate": False,
        },
    },
}

# Render provides the service hostname at runtime.
render_hostname = os.environ.get("RENDER_EXTERNAL_HOSTNAME")
if render_hostname:
    ALLOWED_HOSTS = [*ALLOWED_HOSTS, render_hostname]
    CSRF_TRUSTED_ORIGINS = [f"https://{render_hostname}"]

# En production, PostgreSQL est obligatoire
DATABASES = {"default": env.db("DATABASE_URL")}  # noqa: F405

SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}