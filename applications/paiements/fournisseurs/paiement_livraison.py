# paiements : fournisseurs/cash_on_delivery.py
from .base import FournisseurPaiement, ResultatPaiement


class FournisseurLivraison(FournisseurPaiement):
    """Le client paie en espèces ou sur place à la livraison : rien à brancher."""

    code = "livraison"

    def initier(self, paiement):
        # Le paiement reste « en attente » jusqu'à la livraison de la commande
        return ResultatPaiement(statut="en_attente")