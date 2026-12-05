# tarifs : selectors.py
from django.utils import timezone

from .models import Tarif


class TarifManquant(Exception):
    """Aucun prix n'est défini pour cet article dans cette zone à cette date."""


def tarif_en_vigueur(code_article, zone, date_ref=None):
    """Renvoie le Tarif applicable à la date donnée (aujourd'hui par défaut), ou None."""
    date_ref = date_ref or timezone.localdate()
    return (
        Tarif.objects.filter(article__code=code_article, zone=zone, date_effet__lte=date_ref)
        .order_by("-date_effet")
        .first()
    )


def prix_ou_erreur(code_article, zone, date_ref=None):
    """Renvoie le montant (Decimal) ou lève TarifManquant."""
    tarif = tarif_en_vigueur(code_article, zone, date_ref)
    if tarif is None:
        raise TarifManquant(f"Pas de prix pour « {code_article} » dans la zone « {zone.nom} ».")
    return tarif.montant