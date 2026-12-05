from django.core.management.base import BaseCommand

from applications.personnalisation.models import OptionGateau
from applications.tarifs.models import ArticleTarifaire

GOUTS = [
    "Quatre-quarts",
    "Chocolat",
    "Vanille",
    "Citron",
    "Orange",
    "Marbré vanille-chocolat",
    "Noix de coco",
    "Carotte",
    "Lait concentré",
    "Patate douce",
    "Maïs et vanille",
]

ARTICLES = [
    ("gateau_part", "Prix d'une part de gâteau", "gateau"),
    ("gateau_etage_supp", "Supplément par étage supplémentaire", "gateau"),
]


class Command(BaseCommand):
    help = "Crée les goûts de gâteau du client et les articles de prix nécessaires au calcul."

    def handle(self, *args, **options):
        for ordre, nom in enumerate(GOUTS, start=1):
            OptionGateau.objects.get_or_create(
                type=OptionGateau.Type.GOUT, nom=nom, defaults={"ordre": ordre}
            )
        for code, nom, categorie in ARTICLES:
            ArticleTarifaire.objects.get_or_create(
                code=code, defaults={"nom": nom, "categorie": categorie}
            )
        self.stdout.write(
            self.style.SUCCESS(
                f"{len(GOUTS)} goûts créés. Il reste à saisir les prix dans l'admin (Tarifs)."
            )
        )