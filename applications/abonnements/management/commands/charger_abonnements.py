from datetime import date

from django.core.management.base import BaseCommand

from applications.abonnements.models import Avantage, FormuleAbonnement, PalierCips, ReglagesAbonnements
from applications.noyau.models import ZoneTarifaire
from applications.tarifs.models import ArticleTarifaire, Tarif

# (code, nom, ordre, quota partenaires, avantages)
FORMULES = [
    ("essentielle", "Essentielle", 1, 15, [
        "Gâteau de 4 parts offert",
        "Livraison gratuite du gâteau",
        "Réduction sur les commandes",
        "Possibilité d'inclure une personne supplémentaire",
        "Priorité de réservation",
        "Possibilité de couvrir un événement par an, par tirage au sort",
    ]),
    ("confort", "Confort", 2, 10, [
        "Gâteau de 6 parts offert",
        "Livraison gratuite du gâteau",
        "Petite décoration gratuite",
        "Cadeau surprise pendant l'année",
        "Priorité de réservation",
    ]),
    ("premium", "Premium", 3, 5, [
        "Gâteau de 10 parts offert",
        "Décoration offerte",
        "Livraison gratuite d'un gâteau",
        "Coiffure homme ou femme gratuite",
        "Possibilité d'inclure une personne supplémentaire",
        "Priorité de réservation",
        "Possibilité de couvrir un événement par an, par tirage au sort",
        "Invitations VIP et offres spéciales",
        "Accès prioritaire",
        "Accompagnement personnalisé",
        "Participation aux projets SAJOI",
    ]),
]

# Formules concernées. [À CONFIRMER avec le client] : modifiable ensuite dans l'administration.
FORMULES_PERSONNE_SUPPLEMENTAIRE = {"essentielle", "premium"}
FORMULES_TIRAGE_AU_SORT = {"essentielle", "premium"}

# Prix communiqués par le client : (formule, zone) -> (annuel, mensuel, partenaire par mois)
PRIX = {
    ("essentielle", "afrique"): (3000, 300, 500),
    ("confort", "afrique"): (5000, 500, 1000),
    ("premium", "afrique"): (10000, 1000, 2000),
    # Autres continents, en dollars canadiens. Prix partenaire non communiqué : laissé vide.
    ("essentielle", "international"): (70, 7, None),
    ("confort", "international"): (110, 11, None),
    ("premium", "international"): (250, 25, None),
}

# Seuils du CIPS communiqués par le client : (seuil en FCFA, parts)
PALIERS_CIPS = [(50000, 1), (100000, 2), (200000, 5)]

TYPES = [("an", "annuel", 0), ("mois", "mensuel", 1), ("partenaire-mois", "client partenaire, par mois", 2)]


class Command(BaseCommand):
    help = "Crée les 3 formules d'abonnement, leurs avantages et leurs prix (valeurs du client)."

    def handle(self, *args, **options):
        ReglagesAbonnements.charger()
        zones = {z.code: z for z in ZoneTarifaire.objects.all()}
        for code, nom, ordre, quota, avantages in FORMULES:
            formule, created = FormuleAbonnement.objects.get_or_create(
                code=code, defaults={"nom": nom, "ordre": ordre, "quota_partenaires": quota}
            )
            if created:
                formule.personne_supplementaire_possible = code in FORMULES_PERSONNE_SUPPLEMENTAIRE
                formule.tirage_au_sort_evenement = code in FORMULES_TIRAGE_AU_SORT
                formule.save()
            if not formule.avantages.exists():
                for i, libelle in enumerate(avantages, start=1):
                    Avantage.objects.create(formule=formule, libelle=libelle, ordre=i)
            for suffixe, libelle_type, position in TYPES:
                article, _ = ArticleTarifaire.objects.get_or_create(
                    code=f"abo-{code}-{suffixe}",
                    defaults={"nom": f"Abonnement {nom}, {libelle_type}", "categorie": ArticleTarifaire.Categorie.ABONNEMENT},
                )
                for code_zone, zone in zones.items():
                    montant = PRIX.get((code, code_zone), (None, None, None))[position]
                    if montant is not None:
                        Tarif.objects.get_or_create(
                            article=article, zone=zone, date_effet=date(2026, 1, 1), defaults={"montant": montant}
                        )
        if not PalierCips.objects.exists():
            for seuil, parts in PALIERS_CIPS:
                PalierCips.objects.create(seuil=seuil, parts=parts)
        if not zones:
            self.stdout.write(self.style.WARNING("Aucune zone de prix : lancez d'abord charger_donnees_initiales."))
        self.stdout.write(self.style.SUCCESS("Formules d'abonnement prêtes."))