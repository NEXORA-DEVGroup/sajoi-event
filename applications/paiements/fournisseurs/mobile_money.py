# paiements : fournisseurs/mobile_money.py
from .base import FournisseurPaiement, PrestataireNonConfigure


class FournisseurMobileMoney(FournisseurPaiement):
    """Paiement Mobile Money. À brancher quand le prestataire et les opérateurs seront choisis."""

    code = "mobile_money"

    def initier(self, paiement):
        raise PrestataireNonConfigure("Le paiement Mobile Money n'est pas encore branché.")