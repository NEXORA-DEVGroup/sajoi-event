# catalogue : selectors.py
from applications.tarifs.selecteurs import tarif_en_vigueur

from .models import Produit


def produits_disponibles(categorie=None):
    """Produits visibles sur le site (actifs, et en stock si le stock est suivi)."""
    produits = Produit.objects.filter(actif=True, categorie__active=True).select_related("categorie")
    if categorie is not None:
        produits = produits.filter(categorie=categorie)
    return [p for p in produits if p.disponible]


def prix_produit(produit, zone, date_ref=None):
    """Renvoie le Tarif applicable au produit dans la zone, ou None si le prix n'est pas saisi."""
    if produit.article_tarifaire_id is None:
        return None
    return tarif_en_vigueur(produit.article_tarifaire.code, zone, date_ref)