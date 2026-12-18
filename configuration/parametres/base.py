# Réglages communs (apps installées, langues fr/en, médias, devises)
from pathlib import Path

import environ

# Racine du projet : le dossier qui contient manage.py
BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("SECRET_KEY")
DEBUG = env.bool("DEBUG", default=False)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=[])

INSTALLED_APPS = [
    "unfold",  # habillage de l'administration : doit précéder django.contrib.admin
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django_htmx",
    # Phase 1
    "applications.noyau",
    "applications.comptes",
    "applications.tarifs",
    "applications.catalogue",
    "applications.personnalisation",
    "applications.commandes",
    "applications.paiements",
    "applications.notifications",
    "applications.tableau_de_bord",
    # Phase 2 (à activer plus tard)
    "applications.abonnements",
    # "applications.services",
]

from configuration.admin_unfold import UNFOLD  # noqa: E402,F401

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django_htmx.middleware.HtmxMiddleware",
]

ROOT_URLCONF = "configuration.urls"
WSGI_APPLICATION = "configuration.wsgi.application"
ASGI_APPLICATION = "configuration.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "gabarits"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# SQLite par défaut pour démarrer sans rien installer.
# Pour PostgreSQL, mettre DATABASE_URL dans .env, par exemple :
# postgres://utilisateur:motdepasse@localhost:5432/sajoi
DATABASES = {
    "default": env.db_url_config(env("DATABASE_URL", default="") or "sqlite:///db.sqlite3")
}
AUTH_USER_MODEL = "comptes.User"
LOGIN_URL = "/comptes/connexion/"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "fr"
LANGUAGES = [("fr", "Français"), ("en", "English")]
TIME_ZONE = "Africa/Ouagadougou"
USE_I18N = True
USE_TZ = True
LOCALE_PATHS = [BASE_DIR / "traductions"]

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "statique"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "medias"

# Devise par défaut (XOF = FCFA). Les prix par pays viendront de l'application tarifs.
DEFAULT_CURRENCY = env("DEFAULT_CURRENCY", default="XOF")

# Adresse publique du site, utilisée dans les liens des emails (confirmation de réception...). En production : https://votre-domaine
URL_DU_SITE = env("URL_DU_SITE", default="http://127.0.0.1:8000")

# Prestataire de paiement en ligne de chaque zone (vide = pas de paiement en ligne pour cette zone).
# Valeurs possibles : "test" (simulation, uniquement en développement) ; les vrais prestataires viendront s'y ajouter.
PAIEMENTS_FOURNISSEURS = {
    "afrique": env("PAIEMENT_FOURNISSEUR_AFRIQUE", default=""),
    "international": env("PAIEMENT_FOURNISSEUR_INTERNATIONAL", default=""),
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# --- Lecture simple du fichier .env ---

def reglage(nom, defaut=""):
    """Lit une variable du fichier .env. Une ligne laissée vide compte comme absente."""
    return env.str(nom, default="") or defaut


def liste(nom):
    """Lit une liste séparée par des virgules, par exemple : exemple.com,www.exemple.com"""
    return [valeur.strip() for valeur in reglage(nom).split(",") if valeur.strip()]


# --- Envoi des emails ---
EMAIL_HOST = reglage("EMAIL_HOST", "localhost")
EMAIL_PORT = int(reglage("EMAIL_PORT", "587"))
EMAIL_HOST_USER = reglage("EMAIL_HOST_USER")
EMAIL_HOST_PASSWORD = reglage("EMAIL_HOST_PASSWORD")
EMAIL_USE_TLS = reglage("EMAIL_USE_TLS", "True").lower() in ("1", "true", "oui", "yes")
DEFAULT_FROM_EMAIL = reglage("DEFAULT_FROM_EMAIL", "SAJOI Event <sajoievent@gmail.com>")
SERVER_EMAIL = DEFAULT_FROM_EMAIL