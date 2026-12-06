from django.core import signing
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from applications.notifications.services import envoyer_email_journalise

from .models import User

SALT = "confirmation-email"
VALIDITE_SECONDES = 3 * 24 * 3600  # le lien est valable 3 jours


def envoyer_confirmation(request, user):
    """Envoie à l'utilisateur le lien qui confirme son adresse email."""
    token = signing.dumps({"uid": user.pk}, salt=SALT)
    lien = request.build_absolute_uri(reverse("comptes:confirmer", args=[token]))
    prenom = user.first_name or "Bonjour"
    corps = (
        f"Bonjour {prenom},\n\nMerci de votre inscription chez SAJOI Event. "
        f"Confirmez votre adresse email en ouvrant ce lien (valable 3 jours) :\n{lien}\n\n"
        "L'équipe SAJOI Event"
    )
    transaction.on_commit(
        lambda: envoyer_email_journalise(user.email, "Confirmez votre adresse email", corps, "confirmation_compte")
    )


def confirmer_email(token):
    """Valide le lien. Renvoie l'utilisateur confirmé, ou None si le lien est invalide ou périmé."""
    try:
        donnees = signing.loads(token, salt=SALT, max_age=VALIDITE_SECONDES)
        user = User.objects.get(pk=donnees["uid"])
    except (signing.BadSignature, User.DoesNotExist, KeyError):
        return None
    if not user.email_verifie:
        user.email_verifie = True
        user.date_verification = timezone.now()
        user.save(update_fields=["email_verifie", "date_verification"])
    return user