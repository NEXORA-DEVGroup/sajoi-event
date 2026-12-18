# paiements : fournisseurs/test.py
import hashlib
import hmac
import json

from django.conf import settings
from django.urls import reverse

from .base import FournisseurPaiement, NotificationPaiement, PrestataireNonConfigure, ResultatPaiement


def signer(corps: bytes) -> str:
    return hmac.new(settings.SECRET_KEY.encode(), corps, hashlib.sha256).hexdigest()


class FournisseurTest(FournisseurPaiement):
    """Prestataire de simulation : le client arrive sur une fausse page de paiement où il choisit « réussi »
    ou « échoué ». Il ne marche qu'en développement (DEBUG), jamais sur le site en ligne."""

    code = "test"
    modes = frozenset({"carte", "mobile_money"})
    reserve_au_developpement = True

    def initier(self, paiement):
        if not settings.DEBUG:
            raise PrestataireNonConfigure("Le prestataire de test n'est utilisable qu'en développement.")
        return ResultatPaiement(
            statut="en_attente",
            url_redirection=reverse("paiements:passerelle_test", args=[paiement.pk]),
            reference=f"TEST-{paiement.pk}",
        )

    def lire_notification(self, request):
        if not settings.DEBUG:
            raise ValueError("Prestataire de test désactivé.")
        if not hmac.compare_digest(request.headers.get("X-Signature", ""), signer(request.body)):
            raise ValueError("Signature invalide.")
        try:
            donnees = json.loads(request.body)
            return NotificationPaiement(reference=str(donnees["reference"]), reussi=donnees["statut"] == "reussi")
        except (ValueError, KeyError, TypeError):
            raise ValueError("Notification illisible.")
