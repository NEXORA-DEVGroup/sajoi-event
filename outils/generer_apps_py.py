"""À lancer une seule fois depuis la racine du projet : python outils/generer_apps_py.py
Écrit le fichier apps.py de chaque application."""
from pathlib import Path

NOMS = {
    "noyau": "Noyau",
    "comptes": "Comptes",
    "tarifs": "Tarifs",
    "catalogue": "Catalogue",
    "personnalisation": "Personnalisation",
    "commandes": "Commandes",
    "paiements": "Paiements",
    "notifications": "Notifications",
    "tableau_de_bord": "Tableau de bord",
    "abonnements": "Abonnements",
    "services": "Services",
}

for dossier, titre in NOMS.items():
    chemin = Path("applications") / dossier / "apps.py"
    classe = "".join(mot.capitalize() for mot in dossier.split("_")) + "Config"
    chemin.write_text(
        "from django.apps import AppConfig\n\n\n"
        f"class {classe}(AppConfig):\n"
        '    default_auto_field = "django.db.models.BigAutoField"\n'
        f'    name = "applications.{dossier}"\n'
        f'    verbose_name = "{titre}"\n',
        encoding="utf-8",
    )
    print("écrit :", chemin)