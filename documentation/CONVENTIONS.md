# Conventions de nommage

Tous les dossiers sont en français, sans accents ni espaces (obligatoire pour que Python puisse les importer).

## Réglages Django à écrire pour utiliser ces noms
- `INSTALLED_APPS` : `applications.noyau`, `applications.comptes`, `applications.tarifs`, `applications.catalogue`, `applications.personnalisation`, `applications.commandes`, `applications.paiements`, `applications.notifications`, `applications.tableau_de_bord`, `applications.abonnements`, `applications.services`
- `TEMPLATES` : `DIRS = [BASE_DIR / "gabarits"]`
- `STATICFILES_DIRS = [BASE_DIR / "statique"]`
- `MEDIA_ROOT = BASE_DIR / "medias"`
- `LOCALE_PATHS = [BASE_DIR / "traductions"]`
- `ROOT_URLCONF = "configuration.urls"`, `WSGI_APPLICATION = "configuration.wsgi.application"`
- Dans le champ `name` de chaque `apps.py` : `applications.<nom de l'application>`

## Noms qui doivent rester en anglais (imposés par Django ou les outils)
`models.py`, `admin.py`, `apps.py`, `urls.py`, `views.py`, `forms.py`, `migrations/`, `manage.py`, `wsgi.py`, `asgi.py`, `__init__.py`, `README.md`, `.env`, `.gitignore`, `.vscode/`.

## Correspondance des dossiers
| Ancien nom | Nom français |
|---|---|
| config | configuration (réglages dans `parametres/`) |
| apps | applications |
| templates | gabarits |
| static / media / locale | statique / medias / traductions |
| docs / requirements / scripts | documentation / dependances / outils |
| core, accounts, pricing, catalog | noyau, comptes, tarifs, catalogue |
| customization, orders, payments | personnalisation, commandes, paiements |
| dashboard, subscriptions, event_services | tableau_de_bord, abonnements, services |
