from django.db import transaction

from applications.noyau.models import ParametresSite
from applications.notifications.services import envoyer_email_journalise

from .models import DemandeDecoration, PhotoDecoration


def _envoyer(destinataire, sujet, corps):
    envoyer_email_journalise(destinataire, sujet, corps, evenement="demande_decoration")


def prevenir(demande):
    prenom = (demande.nom_client.split() or [""])[0]
    surprise = demande.genre == DemandeDecoration.Genre.SURPRISE
    nom_demande = "demande de surprise sur mesure" if surprise else "demande de décoration"
    if demande.email:
        _envoyer(
            demande.email,
            f"Votre {nom_demande} {demande.numero} est reçue",
            f"Bonjour {prenom}, nous avons bien reçu votre {nom_demande} {demande.numero} "
            f"pour le {demande.date_evenement:%d/%m/%Y}. Notre équipe étudie vos informations "
            f"et vous répond avec un devis.\n\nL'équipe SAJOI Event",
        )
    equipe = ParametresSite.charger().email_contact
    if equipe:
        quoi = "une surprise sur mesure" if surprise else "une décoration"
        pour = f" pour {demande.destinataire}" if demande.destinataire else ""
        _envoyer(
            equipe,
            f"Nouvelle {nom_demande} {demande.numero}",
            f"{demande.nom_client} ({demande.telephone}) demande {quoi}{pour} "
            f"({demande.get_type_evenement_display().lower()}) le {demande.date_evenement:%d/%m/%Y} "
            f"à {demande.ville.nom}. {demande.photos.count()} photo(s) jointe(s) dans l'admin.",
        )


@transaction.atomic
def creer_demande_decoration(*, form, pays, client=None, genre=DemandeDecoration.Genre.DECORATION):
    """Enregistre la demande, ses photos, puis prévient le client et l'équipe une fois tout enregistré."""
    demande = form.save(commit=False)
    demande.client = client
    demande.genre = genre
    demande.pays = pays
    demande.devise = pays.zone_tarifaire.devise
    demande.save()
    for image in form.cleaned_data.get("photos", []):
        PhotoDecoration.objects.create(demande=demande, image=image)
    transaction.on_commit(lambda: prevenir(demande))
    return demande