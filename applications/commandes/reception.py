"""Confirmation de réception : le client confirme (ou signale un problème) avec un lien reçu par email."""
from django.conf import settings
from django.core import signing
from django.urls import reverse
from django.utils import timezone

from .models import Commande

SEL = "reception-commande"
DUREE_DU_LIEN = 60 * 60 * 24 * 60  # 60 jours


def jeton(commande):
    return signing.dumps(commande.numero, salt=SEL)


def commande_du_jeton(valeur):
    """La commande désignée par un lien de confirmation, ou None si le lien est faux ou trop ancien."""
    try:
        numero = signing.loads(valeur, salt=SEL, max_age=DUREE_DU_LIEN)
    except signing.BadSignature:
        return None
    return Commande.objects.filter(numero=numero).first()


def chemin(commande):
    return reverse("commandes:reception", args=[jeton(commande)])


def lien_complet(commande):
    return settings.URL_DU_SITE.rstrip("/") + chemin(commande)


def peut_repondre(commande):
    """Le client répond une seule fois, et seulement quand la commande est livrée."""
    return commande.statut == Commande.Statut.LIVREE and not commande.reception


def confirmer_reception(commande):
    if not peut_repondre(commande):
        return False
    commande.reception = Commande.Reception.CONFIRMEE
    commande.reception_le = timezone.now()
    commande.save(update_fields=["reception", "reception_le", "modifie_le"])
    return True


def signaler_probleme(commande, message=""):
    """Le client signale un problème : la commande passe « à vérifier » et le propriétaire est prévenu."""
    if not peut_repondre(commande):
        return False
    commande.reception = Commande.Reception.PROBLEME
    commande.reception_le = timezone.now()
    commande.probleme_message = (message or "").strip()[:1000]
    commande.save(update_fields=["reception", "reception_le", "probleme_message", "modifie_le"])
    _prevenir_proprietaire(commande)
    return True


def _prevenir_proprietaire(commande):
    from applications.noyau.models import ParametresSite
    from applications.notifications.services import envoyer_email_journalise

    destinataire = ParametresSite.charger().email_contact
    if not destinataire:
        return
    corps = (
        f"Le client {commande.nom_client} ({commande.telephone or commande.email}) signale un problème "
        f"avec la commande {commande.numero}"
        + (f", livrée par {commande.livreur.get_full_name() or commande.livreur.username}" if commande.livreur else "")
        + f".\n\nMessage du client : {commande.probleme_message or '(aucun message)'}\n\n"
        "Retrouvez la commande dans Gestion > Commandes (filtre « Problèmes de livraison »)."
    )
    envoyer_email_journalise(destinataire, f"Problème de livraison : commande {commande.numero}", corps,
                             "probleme_livraison", commande)


def envoyer_demande_confirmation(commande):
    """Email envoyé au client dès que la commande est livrée : un lien pour confirmer qu'il a bien tout reçu."""
    from applications.notifications.services import envoyer_email_journalise

    if not commande.email:
        return
    prenom = (commande.nom_client.split() or [""])[0]
    corps = (
        f"Bonjour {prenom},\n\n"
        f"Votre commande {commande.numero} vient d'être livrée. Merci de votre confiance !\n\n"
        "Pouvez-vous nous confirmer que vous l'avez bien reçue ? Un clic suffit :\n"
        f"{lien_complet(commande)}\n\n"
        "S'il y a le moindre souci, vous pouvez aussi nous le signaler depuis ce lien.\n\n"
        "À très bientôt,\nL'équipe SAJOI Event"
    )
    envoyer_email_journalise(commande.email, f"Votre commande {commande.numero} est livrée : confirmez la réception",
                             corps, "confirmation_reception", commande)
