from django.core.management.base import BaseCommand

from applications.noyau.models import TarifLivraison, Ville

# Paliers communiqués par le client pour Ouagadougou et Bobo-Dioulasso (en FCFA)
PALIERS = [
    ("Jusqu'à 5 km", 1000, 1),
    ("Plus de 5 à 10 km", 1500, 2),
    ("Plus de 10 à 15 km", 2500, 3),
]
VILLES = ["Ouagadougou", "Bobo-Dioulasso"]


class Command(BaseCommand):
    help = "Crée les 3 paliers de frais de livraison de Ouagadougou et Bobo-Dioulasso."

    def handle(self, *args, **options):
        for nom in VILLES:
            ville = Ville.objects.filter(nom=nom).first()
            if ville is None:
                self.stdout.write(self.style.WARNING(f"{nom} n'existe pas : lancez d'abord charger_donnees_initiales."))
                continue
            for libelle, frais, ordre in PALIERS:
                TarifLivraison.objects.get_or_create(
                    ville=ville, libelle=libelle, defaults={"frais": frais, "ordre": ordre}
                )
        self.stdout.write(self.style.SUCCESS(
            "Paliers créés. Il reste à ajouter les quartiers de chaque ville dans l'admin (Villes)."
        ))