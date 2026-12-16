from django.db import transaction

from .fournisseurs import obtenir_fournisseur
from .models import MoyenPaiement, Paiement
from .recus import envoyer_recu_commande


def moyens_actifs():
    """Les moyens de paiement proposés au client sur le site."""
    return MoyenPaiement.objects.filter(actif=True)


@transaction.atomic
def initier_paiement(commande):
    """Démarre le paiement d'une commande selon le mode choisi par le client.

    Lève ValueError si le moyen est désactivé, et PrestataireNonConfigure si le prestataire n'est pas branché.
    """
    if not MoyenPaiement.objects.filter(code=commande.mode_paiement, actif=True).exists():
        raise ValueError("Ce moyen de paiement n'est pas disponible.")

    paiement = Paiement.objects.create(
        commande=commande, mode=commande.mode_paiement,
        montant=commande.total, devise=commande.devise,
    )
    resultat = obtenir_fournisseur(commande.mode_paiement).initier(paiement)
    paiement.statut = resultat.statut
    paiement.reference_externe = resultat.reference
    paiement.save(update_fields=["statut", "reference_externe", "modifie_le"])
    if paiement.statut == Paiement.Statut.REUSSI:
        transaction.on_commit(lambda: envoyer_recu_commande(paiement))
    return paiement, resultat


def confirmer_paiement(paiement, reference=""):
    """À appeler quand le prestataire confirme un paiement en ligne (retour de page ou webhook) : le paiement
    devient réussi et le reçu PDF part par email au client."""
    if paiement.statut == Paiement.Statut.REUSSI:
        return paiement
    paiement.statut = Paiement.Statut.REUSSI
    if reference:
        paiement.reference_externe = reference
    paiement.save(update_fields=["statut", "reference_externe", "modifie_le"])
    envoyer_recu_commande(paiement)
    return paiement


def enregistrer_livraison(commande):
    """Quand une commande est livrée, le paiement à la livraison devient encaissé."""
    commande.paiements.filter(
        mode="livraison", statut=Paiement.Statut.EN_ATTENTE
    ).update(statut=Paiement.Statut.REUSSI)