from django.core.management.base import BaseCommand

from applications.catalogue.models import Categorie, Produit

CATEGORIES = [
    ("Pâtisserie", "patisserie", True, 1, "Gâteaux sur mesure, muffins et biscuits personnalisés."),
    ("Décoration", "decoration", True, 2, "Décoration de tout type d'événement, sur demande."),
    ("Surprise", "surprise", True, 3, "Boutique de cadeaux et de surprises, ou une surprise imaginée sur mesure."),
]

PRODUITS_PATISSERIE = [
    ("Muffins", "muffins"),
    ("Biscuits", "biscuits"),
]


class Command(BaseCommand):
    help = "Crée les 3 catégories du site et les produits Muffins et Biscuits."

    def handle(self, *args, **options):
        for nom, slug, sur_mesure, ordre, description in CATEGORIES:
            Categorie.objects.get_or_create(
                slug=slug,
                defaults={"nom": nom, "sur_mesure": sur_mesure, "ordre": ordre, "description": description},
            )
        patisserie = Categorie.objects.get(slug="patisserie")
        for nom, slug in PRODUITS_PATISSERIE:
            Produit.objects.get_or_create(
                slug=slug,
                defaults={"nom": nom, "categorie": patisserie, "personnalisable": True},
            )
        self.stdout.write(self.style.SUCCESS("Catégories et produits de base prêts."))