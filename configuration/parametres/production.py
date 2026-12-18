from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F401,F403
from .base import env, liste, reglage

DEBUG = False

# --- Adresses autorisées : le nom de domaine du site, défini dans .env ---
ALLOWED_HOSTS = liste("ALLOWED_HOSTS")
if not ALLOWED_HOSTS:
    raise ImproperlyConfigured("ALLOWED_HOSTS est vide : indiquez le nom de domaine du site dans le fichier .env.")
CSRF_TRUSTED_ORIGINS = liste("CSRF_TRUSTED_ORIGINS") or [
    f"https://{hote}" for hote in ALLOWED_HOSTS if not hote.startswith(".")
]

# --- Base de données : PostgreSQL obligatoire ---
if not reglage("DATABASE_URL"):
    raise ImproperlyConfigured("DATABASE_URL est vide : indiquez l'adresse de la base PostgreSQL dans le fichier .env.")
DATABASES = {"default": env.db_url_config(reglage("DATABASE_URL"))}
DATABASES["default"]["CONN_MAX_AGE"] = 60

# --- Sécurité (HTTPS) ---
# FORCER_HTTPS=False seulement pour un tout premier essai sans certificat.
FORCER_HTTPS = reglage("FORCER_HTTPS", "True").lower() in ("1", "true", "oui", "yes")
SECURE_SSL_REDIRECT = FORCER_HTTPS
SESSION_COOKIE_SECURE = FORCER_HTTPS
CSRF_COOKIE_SECURE = FORCER_HTTPS
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# Commencer court : une fois le HTTPS vérifié, passer HSTS_SECONDS à 31536000 (un an) dans .env
SECURE_HSTS_SECONDS = int(reglage("HSTS_SECONDS", "3600")) if FORCER_HTTPS else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = FORCER_HTTPS
X_FRAME_OPTIONS = "DENY"

# --- Emails : envoi réel par SMTP ---
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"

# --- Fichiers statiques servis par WhiteNoise (les photos téléversées sont servies par le serveur web) ---
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

# --- Photos téléversées servies par Django : seulement sans serveur web devant (démo Render).
# En production avec nginx, laisser SERVIR_MEDIAS à False : nginx sert /media/.
# Render définit RENDER=true : la démo sert ses médias même sans la variable.
SERVIR_MEDIAS = reglage("SERVIR_MEDIAS", reglage("RENDER", "False")).lower() in ("1", "true", "oui", "yes")

# --- Adresse publique du site (liens des emails) : sur Render, l'adresse fournie par Render si URL_DU_SITE est absente.
URL_DU_SITE = reglage("URL_DU_SITE", reglage("RENDER_EXTERNAL_URL", "")).rstrip("/") or URL_DU_SITE  # noqa: F405

# --- Journaux : tout va dans la sortie du service (journalctl) ---
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"simple": {"format": "{asctime} {levelname} {name} {message}", "style": "{"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "simple"}},
    "root": {"handlers": ["console"], "level": "WARNING"},
}