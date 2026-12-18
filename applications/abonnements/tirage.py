"""Tirage au sort annuel : un abonné actif voit un de ses événements couvert par SAJOI."""
import random

from django.db import transaction
from django.utils import timezone

from applications.notifications.services import envoyer_email_journalise

from .models import Abonnement, TirageAuSort


def participants():
    """Les abonnés qui participent : abonnement actif (donc à jour de ses paiements) d'une formule concernée."""
    return Abonnement.objects.filter(
        statut=Abonnement.Statut.ACTIF, formule__tirage_au_sort_evenement=True
    ).select_related("client", "formule")


@transaction.atomic
def effectuer_tirage(annee, par=None):
    """Tire un gagnant au hasard (générateur sécurisé du système). Un seul tirage par année."""
    if TirageAuSort.objects.filter(annee=annee).exists():
        raise ValueError(f"Le tirage {annee} a déjà été effectué.")
    liste = list(participants())
    if not liste:
        raise ValueError("Aucun abonné ne participe au tirage pour le moment.")
    gagnant = random.SystemRandom().choice(liste)
    tirage = TirageAuSort.objects.create(annee=annee, abonnement=gagnant, par=par, participants=len(liste))
    transaction.on_commit(lambda: prevenir_gagnant(tirage))
    return tirage


def prevenir_gagnant(tirage):
    abonnement = tirage.abonnement
    client = abonnement.client
    if not client.email:
        return
    prenom = client.first_name or "Bonjour"
    envoyer_email_journalise(
        client.email, f"Félicitations : vous êtes tiré au sort {tirage.annee} !",
        f"Bonjour {prenom},\n\nBonne nouvelle : vous avez été tiré au sort parmi les abonnés {abonnement.formule.nom} "
        f"de SAJOI Event. Un de vos événements de l'année {tirage.annee} sera couvert par nos soins.\n\n"
        "Notre équipe vous contacte très vite pour choisir l'événement et organiser tout cela avec vous.\n\n"
        "L'équipe SAJOI Event",
        "tirage_au_sort",
    )


def tirage_gagne(abonnement):
    """Le tirage que cet abonnement a gagné cette année, ou None."""
    return abonnement.tirages_gagnes.filter(annee=timezone.localdate().year).first()
