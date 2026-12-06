import re

from .canaux import CANAUX
from .models import JournalMessage, MessageModele


def remplir(texte, valeurs):
    """Remplace {mot} par sa valeur. Un mot inconnu reste tel quel."""
    return re.sub(r"\{(\w+)\}", lambda m: str(valeurs.get(m.group(1), m.group(0))), texte)


def notifier_commande(commande, evenement):
    """Envoie les messages actifs prévus pour cette étape et garde une trace de chaque envoi.
    Une erreur d'envoi n'empêche jamais la commande de continuer."""
    valeurs = {
        "prenom": (commande.nom_client.split() or [""])[0],
        "numero": commande.numero,
        "adresse": commande.adresse_livraison,
        "total": f"{commande.total:.0f}",
        "devise": commande.devise,
    }
    for modele in MessageModele.objects.filter(evenement=evenement, actif=True):
        sujet = remplir(modele.sujet, valeurs)
        corps = remplir(modele.corps, valeurs)
        destinataire = commande.email if modele.canal == "email" else commande.telephone
        base = dict(commande=commande, evenement=evenement, canal=modele.canal,
                    destinataire=destinataire, sujet=sujet, corps=corps)
        if not destinataire:
            JournalMessage.objects.create(
                statut=JournalMessage.Statut.IGNORE, erreur="Pas de coordonnée pour ce canal.", **base
            )
            continue
        try:
            CANAUX[modele.canal](destinataire, sujet, corps)
            JournalMessage.objects.create(statut=JournalMessage.Statut.ENVOYE, **base)
        except Exception as erreur:  # noqa: BLE001
            JournalMessage.objects.create(
                statut=JournalMessage.Statut.ECHOUE, erreur=str(erreur), **base
            )


def envoyer_email_journalise(destinataire, sujet, corps, evenement, commande=None):
    """Envoie un email et garde une trace dans le journal. Une erreur d'envoi ne bloque jamais l'appelant."""
    base = dict(commande=commande, evenement=evenement, canal="email",
                destinataire=destinataire, sujet=sujet, corps=corps)
    try:
        CANAUX["email"](destinataire, sujet, corps)
        JournalMessage.objects.create(statut=JournalMessage.Statut.ENVOYE, **base)
    except Exception as erreur:  # noqa: BLE001
        JournalMessage.objects.create(statut=JournalMessage.Statut.ECHOUE, erreur=str(erreur), **base)