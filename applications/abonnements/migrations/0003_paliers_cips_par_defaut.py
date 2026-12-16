from django.db import migrations

PALIERS = [(50000, 1), (100000, 2), (200000, 5)]  # [À CONFIRMER] avec le client


def creer_paliers(apps, schema_editor):
    Palier = apps.get_model("abonnements", "PalierCips")
    if not Palier.objects.exists():
        for seuil, parts in PALIERS:
            Palier.objects.create(seuil=seuil, parts=parts)


class Migration(migrations.Migration):
    dependencies = [("abonnements", "0002_moteurs_avantages_et_cips")]
    operations = [migrations.RunPython(creer_paliers, migrations.RunPython.noop)]
