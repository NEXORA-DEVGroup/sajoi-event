# paiements : fournisseurs/__init__.py
from django.conf import settings

from .base import PrestataireNonConfigure
from .paiement_livraison import FournisseurLivraison
from .test import FournisseurTest

# Les prestataires connus. Les vrais s'ajoutent ici, par exemple : "cinetpay": FournisseurCinetPay, "stripe": FournisseurStripe
PRESTATAIRES = {
    "test": FournisseurTest,
}


def prestataire_de_zone(zone_code):
    """Le prestataire en ligne qui encaisse pour une zone (réglage PAIEMENTS_FOURNISSEURS), ou None."""
    code = (getattr(settings, "PAIEMENTS_FOURNISSEURS", {}).get(zone_code) or "").strip().lower()
    classe = PRESTATAIRES.get(code)
    if classe is None or (classe.reserve_au_developpement and not settings.DEBUG):
        return None
    return classe()


def modes_en_ligne(zone_code):
    """Les moyens de paiement en ligne que la zone peut proposer (vide si aucun prestataire n'est branché)."""
    prestataire = prestataire_de_zone(zone_code)
    return set(prestataire.modes) if prestataire else set()


def obtenir_fournisseur(mode, zone_code=""):
    if mode == "livraison":
        return FournisseurLivraison()
    prestataire = prestataire_de_zone(zone_code)
    if prestataire is None or mode not in prestataire.modes:
        raise PrestataireNonConfigure("Ce moyen de paiement n'est pas encore disponible pour ce pays.")
    return prestataire
