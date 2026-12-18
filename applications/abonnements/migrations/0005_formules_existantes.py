from django.db import migrations

PERSONNE = "Possibilité d'inclure une personne supplémentaire"
TIRAGE = "Possibilité de couvrir un événement par an, par tirage au sort"


def mettre_a_jour(apps, schema_editor):
    """Informations du client : Essentielle peut inclure une personne de plus ; le tirage au sort annuel
    couvre un événement. [À CONFIRMER] : réglable ensuite dans l'administration."""
    Formule = apps.get_model("abonnements", "FormuleAbonnement")
    Avantage = apps.get_model("abonnements", "Avantage")
    for formule in Formule.objects.filter(code__in=["essentielle", "premium"]):
        formule.personne_supplementaire_possible = True
        formule.tirage_au_sort_evenement = True
        formule.save()
        libelles = list(formule.avantages.values_list("libelle", flat=True))
        ordre = (formule.avantages.order_by("-ordre").values_list("ordre", flat=True).first() or 0)
        for libelle in (PERSONNE, TIRAGE):
            if libelle not in libelles and not any(
                l.startswith(libelle[:30]) for l in libelles
            ):
                ordre += 1
                Avantage.objects.create(formule=formule, libelle=libelle, ordre=ordre)
        # l'ancienne mention du tirage sans « au sort » devient la nouvelle
        formule.avantages.filter(libelle="Possibilité de couvrir un événement par an").update(libelle=TIRAGE)


class Migration(migrations.Migration):
    dependencies = [("abonnements", "0004_personne_supplementaire_et_tirage")]
    operations = [migrations.RunPython(mettre_a_jour, migrations.RunPython.noop)]
