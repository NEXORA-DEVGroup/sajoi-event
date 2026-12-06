import os
from uuid import uuid4

from django.core.files.storage import default_storage
from django.shortcuts import get_object_or_404, redirect, render

from applications.commandes.panier import Panier
from applications.noyau.contexte import zone_courante

from .forms import PersonnalisationProduitForm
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

    form = None
    if produit.personnalisable and produit.disponible and tarif:
        form = PersonnalisationProduitForm(request.POST or None, request.FILES or None)
        if request.method == "POST" and form.is_valid():
            d = form.cleaned_data
            details = {"nom_a_inscrire": d["nom_a_inscrire"], "precisions": d["precisions"]}
            if d.get("modele"):
                extension = os.path.splitext(d["modele"].name)[1].lower()
                details["modele"] = default_storage.save(f"modeles/{uuid4().hex}{extension}", d["modele"])
            Panier(request.session).ajouter_produit(produit.pk, d["quantite"], details)
            return redirect("commandes:panier")

    return render(request, "catalogue/fiche_produit.html", {"produit": produit, "tarif": tarif, "form": form})