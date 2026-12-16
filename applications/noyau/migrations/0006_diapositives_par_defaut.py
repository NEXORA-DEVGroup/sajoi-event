"""Enregistre les diapositives de l'accueil dont l'image est présente dans medias/accueil/.

Ainsi la démo Render les a dès le build (migrate), sans dépendre de la commande
de build. Ne crée pas de doublon et ne touche pas aux diapositives existantes.
"""
from pathlib import Path

from django.conf import settings
from django.db import migrations


def ajouter_diapositives(apps, schema_editor):
    from applications.noyau.management.commands.charger_diapositives import DIAPOSITIVES

    DiapositiveAccueil = apps.get_model("noyau", "DiapositiveAccueil")
    dossier = Path(settings.MEDIA_ROOT) / "accueil"
    for fichier, legende, lien, ordre in DIAPOSITIVES:
        if (dossier / fichier).exists():
            DiapositiveAccueil.objects.get_or_create(
                image=f"accueil/{fichier}", defaults={"legende": legende, "lien": lien, "ordre": ordre},
            )


class Migration(migrations.Migration):
    dependencies = [("noyau", "0005_diapositives_format")]
    operations = [migrations.RunPython(ajouter_diapositives, migrations.RunPython.noop)]
