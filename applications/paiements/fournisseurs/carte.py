# paiements : fournisseurs/card.py
from .base import FournisseurPaiement, PrestataireNonConfigure


class FournisseurCarte(FournisseurPaiement):
    """Paiement par carte Visa. À brancher quand le prestataire sera choisi."""

    code = "carte"

    def initier(self, paiement):
        raise PrestataireNonConfigure("Le paiement par carte n'est pas encore branché.")