# Vues de catalogue
from django.shortcuts import get_object_or_404, render

from applications.noyau.contexte import zone_courante

from .models import Categorie, Produit
from .selecteurs import prix_produit, produits_disponibles


def liste_categorie(request, slug):
    categorie = get_object_or_404(Categorie, slug=slug, active=True)
    zone = zone_courante(request)
    cartes = [(p, prix_produit(p, zone) if zone else None) for p in produits_disponibles(categorie)]
    return render(request, "catalogue/liste_produits.html", {"categorie": categorie, "cartes": cartes})


def fiche_produit(request, slug):
    produit = get_object_or_404(Produit, slug=slug, actif=True, categorie__active=True)
    zone = zone_courante(request)
    tarif = prix_produit(produit, zone) if zone else None
    return render(request, "catalogue/fiche_produit.html", {"produit": produit, "tarif": tarif})