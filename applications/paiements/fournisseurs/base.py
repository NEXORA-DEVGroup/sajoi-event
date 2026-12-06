# paiements : fournisseurs/base.py
from dataclasses import dataclass


class PrestataireNonConfigure(Exception):
    """Le prestataire de ce moyen de paiement n'est pas encore branché."""


@dataclass
class ResultatPaiement:
    """Ce que renvoie un fournisseur quand on démarre un paiement."""

    statut: str  # "en_attente", "reussi" ou "echoue"
    url_redirection: str = ""  # page du prestataire où envoyer le client (carte, Mobile Money)
    reference: str = ""


class FournisseurPaiement:
    """Modèle commun : chaque moyen de paiement écrit sa propre version de `initier`."""

    code = ""

    def initier(self, paiement):
        raise NotImplementedError