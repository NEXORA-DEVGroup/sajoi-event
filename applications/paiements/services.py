from django.db import transaction

from .fournisseurs import modes_en_ligne, obtenir_fournisseur
from .models import MoyenPaiement, Paiement
from .recus import envoyer_recu_commande


def moyens_actifs():
    """Les moyens de paiement activés par l'administrateur."""
    return MoyenPaiement.objects.filter(actif=True)


def moyens_disponibles(zone):
    """Les moyens proposés au client : le paiement à la livraison, et les moyens en ligne que le prestataire
    de sa zone sait encaisser (rien en ligne tant qu'aucun prestataire n'est branché pour cette zone)."""
    en_ligne = modes_en_ligne(zone.code) if zone else set()
    return [m for m in moyens_actifs() if m.code == "livraison" or m.code in en_ligne]


@transaction.atomic
def initier_paiement(commande, mode=None):
    """Démarre le paiement d'une commande, selon son mode ou celui qu'on indique (nouvel essai).

    Lève ValueError si le moyen est désactivé, et PrestataireNonConfigure si le prestataire de la zone
    ne peut pas l'encaisser.
    """
    mode = mode or commande.mode_paiement
    if not MoyenPaiement.objects.filter(code=mode, actif=True).exists():
        raise ValueError("Ce moyen de paiement n'est pas disponible.")
    fournisseur = obtenir_fournisseur(mode, commande.zone_tarifaire.code)

    # Un nouvel essai remplace les paiements en ligne restés en attente
    commande.paiements.filter(statut=Paiement.Statut.EN_ATTENTE).exclude(mode="livraison").update(
        statut=Paiement.Statut.ECHOUE
    )
    paiement = Paiement.objects.create(
        commande=commande, mode=mode, montant=commande.total, devise=commande.devise,
    )
    resultat = fournisseur.initier(paiement)
    paiement.statut = resultat.statut
    paiement.reference_externe = resultat.reference
    paiement.save(update_fields=["statut", "reference_externe", "modifie_le"])
    if mode != commande.mode_paiement:
        commande.mode_paiement = mode
        commande.save(update_fields=["mode_paiement"])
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


def echouer_paiement(paiement):
    """Le prestataire annonce un échec : seul un paiement encore en attente passe à « échoué »."""
    if paiement.statut == Paiement.Statut.EN_ATTENTE:
        paiement.statut = Paiement.Statut.ECHOUE
        paiement.save(update_fields=["statut", "modifie_le"])
    return paiement


def enregistrer_livraison(commande):
    """Quand une commande est livrée, le paiement à la livraison devient encaissé."""
    commande.paiements.filter(
        mode="livraison", statut=Paiement.Statut.EN_ATTENTE
    ).update(statut=Paiement.Statut.REUSSI)
