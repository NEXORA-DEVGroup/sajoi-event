# Réglages de développement
from .base import *  # noqa: F401,F403

DEBUG = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]

# Les emails s'affichent dans le terminal pendant le développement
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"