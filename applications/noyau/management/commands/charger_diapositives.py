"""Ajoute au diaporama de l'accueil les images déjà copiées dans medias/accueil/.

Sûr à relancer : une image déjà enregistrée n'est pas ajoutée deux fois.
Les images se gèrent ensuite dans l'admin (Diapositives de l'accueil).
"""
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from applications.noyau.models import DiapositiveAccueil

# (fichier, légende, lien, ordre)
DIAPOSITIVES = [
    ("01-gateau-violet-roses.jpg", "Gâteau violet aux roses", "/catalogue/patisserie/", 1),
    ("02-voiture-surprise.jpg", "Voiture surprise", "/catalogue/surprise/", 2),
    ("03-decoration-mariage-rose.jpg", "Décoration de mariage rose et or", "/decoration/", 3),
    ("04-gateau-mariage-rose.jpg", "Gâteau de mariage à étages", "/gateau/", 4),
    ("05-salle-reception-bleue.jpg", "Salle de réception décorée en bleu et blanc", "/decoration/", 5),
    ("06-gateau-papillons-roses.jpg", "Gâteau rose aux papillons", "/catalogue/patisserie/", 6),
    ("07-alliances-et-rose.jpg", "Votre mariage, notre savoir-faire", "/decoration/", 7),
    ("08-gateau-coeurs.jpg", "Gâteau personnalisé avec message", "/gateau/", 8),
]


class Command(BaseCommand):
    help = "Ajoute au diaporama de l'accueil les images présentes dans medias/accueil/."

    def handle(self, *args, **options):
        dossier = Path(settings.MEDIA_ROOT) / "accueil"
        ajoutees = manquantes = 0
        for fichier, legende, lien, ordre in DIAPOSITIVES:
            if not (dossier / fichier).exists():
                manquantes += 1
                self.stdout.write(self.style.WARNING(f"Fichier absent : medias/accueil/{fichier}"))
                continue
            _, cree = DiapositiveAccueil.objects.get_or_create(
                image=f"accueil/{fichier}", defaults={"legende": legende, "lien": lien, "ordre": ordre},
            )
            ajoutees += cree
        self.stdout.write(self.style.SUCCESS(
            f"{ajoutees} diapositive(s) ajoutée(s), {manquantes} fichier(s) manquant(s)."))
