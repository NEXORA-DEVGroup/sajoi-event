# Moteur du CIPS : points gagnés par les clients partenaires, seuils de parts, remise à zéro.
# Rien ne s'enregistre tant que le programme partenaire n'est pas ouvert dans les réglages.
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone

from .models import Abonnement, EcritureCips, Echeance, PalierCips, ReglagesAbonnements


def _arrondi(montant):
    return Decimal(montant).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _ecrire(abonnement, type_, base, montant, reference):
    """Crée l'écriture une seule fois : une même référence ne compte pas deux fois."""
    try:
        with transaction.atomic():
            return EcritureCips.objects.create(
                abonnement=abonnement, type=type_, base=base, montant=montant, reference=reference
            )
    except IntegrityError:
        return None


def enregistrer_cotisation(echeance):
    """Ajoute la part de la cotisation payée. Sans effet pour un abonné simple ou programme fermé."""
    reglages = ReglagesAbonnements.charger()
    abonnement = echeance.abonnement
    if not reglages.programme_partenaire_actif or abonnement.type != Abonnement.Type.PARTENAIRE:
        return None
    points = _arrondi(echeance.montant * reglages.cips_taux_cotisation / 100)
    return _ecrire(abonnement, EcritureCips.Type.COTISATION, echeance.montant, points, f"ech-{echeance.pk}")


def enregistrer_achat(commande):
    """Ajoute la part d'une commande livrée au compte CIPS du client, s'il est partenaire actif."""
    reglages = ReglagesAbonnements.charger()
    if not reglages.programme_partenaire_actif or not commande.client_id:
        return None
    abonnement = Abonnement.objects.filter(
        client_id=commande.client_id, type=Abonnement.Type.PARTENAIRE, statut=Abonnement.Statut.ACTIF,
    ).first()
    # Les montants de devises différentes ne s'additionnent pas
    if abonnement is None or abonnement.devise != commande.devise:
        return None
    base = commande.total - (commande.frais_livraison if reglages.cips_achats_hors_livraison else 0)
    if base <= 0:
        return None
    points = _arrondi(base * reglages.cips_taux_achats / 100)
    return _ecrire(abonnement, EcritureCips.Type.ACHAT, base, points, f"cmd-{commande.pk}")


def _depuis_derniere_remise(abonnement):
    ecritures = abonnement.ecritures_cips.all()
    derniere = ecritures.filter(type=EcritureCips.Type.REMISE_A_ZERO).order_by("-id").first()
    return ecritures.filter(id__gt=derniere.id) if derniere else ecritures


def points(abonnement):
    """Points CIPS accumulés depuis la dernière remise à zéro."""
    return _depuis_derniere_remise(abonnement).aggregate(t=Sum("montant"))["t"] or Decimal("0")


def achats_cumules(abonnement):
    ecritures = _depuis_derniere_remise(abonnement).filter(type=EcritureCips.Type.ACHAT)
    return ecritures.aggregate(t=Sum("base"))["t"] or Decimal("0")


def valeur_pour_seuils(abonnement):
    """Le montant comparé aux seuils, selon le réglage choisi."""
    if ReglagesAbonnements.charger().cips_base_seuils == ReglagesAbonnements.BaseSeuils.ACHATS:
        return achats_cumules(abonnement)
    return points(abonnement)


def parts_acquises(abonnement):
    valeur = valeur_pour_seuils(abonnement)
    palier = PalierCips.objects.filter(seuil__lte=valeur).order_by("-seuil").first()
    return palier.parts if palier else 0


def prochain_palier(abonnement):
    return PalierCips.objects.filter(seuil__gt=valeur_pour_seuils(abonnement)).order_by("seuil").first()


def appliquer_remises_a_zero(aujourdhui=None):
    """À lancer chaque jour : un paiement manqué remet à zéro la progression du client partenaire.
    Renvoie le nombre de comptes remis à zéro."""
    reglages = ReglagesAbonnements.charger()
    if not reglages.programme_partenaire_actif or not reglages.cips_remise_a_zero:
        return 0
    aujourdhui = aujourdhui or timezone.localdate()
    limite = aujourdhui - timedelta(days=reglages.cips_jours_avant_remise)
    manquees = Echeance.objects.filter(
        abonnement__type=Abonnement.Type.PARTENAIRE,
        statut__in=[Echeance.Statut.A_PAYER, Echeance.Statut.EN_RETARD],
        date_echeance__lt=limite,
        abonnement__statut__in=[Abonnement.Statut.ACTIF, Abonnement.Statut.SUSPENDU],
    ).select_related("abonnement")
    nombre = 0
    for echeance in manquees:
        abonnement = echeance.abonnement
        solde = points(abonnement)
        if solde == 0:
            continue
        if _ecrire(abonnement, EcritureCips.Type.REMISE_A_ZERO, 0, -solde, f"retard-{echeance.pk}"):
            nombre += 1
    return nombre


def liste_paliers(abonnement):
    """Tous les paliers, avec une indication de ceux déjà atteints par cet abonnement."""
    valeur = valeur_pour_seuils(abonnement)
    return [{"seuil": p.seuil, "parts": p.parts, "atteint": valeur >= p.seuil} for p in PalierCips.objects.order_by("seuil")]
