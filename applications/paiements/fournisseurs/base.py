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


@dataclass
class NotificationPaiement:
    """Ce que le prestataire annonce au site (webhook) : tel paiement est réussi ou a échoué."""

    reference: str
    reussi: bool


class FournisseurPaiement:
    """Modèle commun d'un prestataire de paiement en ligne.

    Pour en brancher un vrai (CinetPay, Stripe...), écrire une classe avec :
    - `code` : le nom court, utilisé dans le réglage de la zone et dans l'adresse de notification ;
    - `modes` : les moyens qu'il sait encaisser ("carte", "mobile_money") ;
    - `initier(paiement)` : crée le paiement chez le prestataire et renvoie l'adresse où envoyer le client ;
    - `lire_notification(request)` : vérifie la signature de l'appel du prestataire et renvoie une
      NotificationPaiement (lève ValueError si l'appel n'est pas authentique).
    Puis l'ajouter à PRESTATAIRES dans fournisseurs/__init__.py.
    """

    code = ""
    modes = frozenset()
    reserve_au_developpement = False

    def initier(self, paiement):
        raise NotImplementedError

    def lire_notification(self, request):
        raise NotImplementedError
