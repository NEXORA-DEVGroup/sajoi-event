from django.db import transaction

from applications.noyau.models import ParametresSite
from applications.notifications.canaux import CANAUX
from applications.notifications.models import JournalMessage

from .models import DemandeDecoration, PhotoDecoration


def _envoyer(destinataire, sujet, corps):
    """Envoie un email et garde une trace. Une erreur d'envoi ne bloque jamais la demande."""
    base = dict(commande=None, evenement="demande_decoration", canal="email",
                destinataire=destinataire, sujet=sujet, corps=corps)
    try:
        CANAUX["email"](destinataire, sujet, corps)
        JournalMessage.objects.create(statut=JournalMessage.Statut.ENVOYE, **base)
    except Exception as erreur:  # noqa: BLE001
        JournalMessage.objects.create(statut=JournalMessage.Statut.ECHOUE, erreur=str(erreur), **base)


def prevenir(demande):
    prenom = (demande.nom_client.split() or [""])[0]
    if demande.email:
        _envoyer(
            demande.email,
            f"Votre demande de décoration {demande.numero} est reçue",
            f"Bonjour {prenom}, nous avons bien reçu votre demande de décoration {demande.numero} "
            f"pour le {demande.date_evenement:%d/%m/%Y}. Notre équipe étudie vos informations "
            f"et vous répond avec un devis.\n\nL'équipe SAJOI Event",
        )
    equipe = ParametresSite.charger().email_contact
    if equipe:
        _envoyer(
            equipe,
            f"Nouvelle demande de décoration {demande.numero}",
            f"{demande.nom_client} ({demande.telephone}) demande une décoration "
            f"{demande.get_type_evenement_display().lower()} le {demande.date_evenement:%d/%m/%Y} "
            f"à {demande.ville.nom}. {demande.photos.count()} photo(s) jointe(s) dans l'admin.",
        )


@transaction.atomic
def creer_demande_decoration(*, form, pays, client=None):
    """Enregistre la demande, ses photos, puis prévient le client et l'équipe une fois tout enregistré."""
    demande = form.save(commit=False)
    demande.client = client
    demande.pays = pays
    demande.devise = pays.zone_tarifaire.devise
    demande.save()
    for image in form.cleaned_data.get("photos", []):
        PhotoDecoration.objects.create(demande=demande, image=image)
    transaction.on_commit(lambda: prevenir(demande))
    return demande