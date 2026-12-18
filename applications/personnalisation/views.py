import os
from uuid import uuid4

from django.core.files.storage import default_storage
from django.shortcuts import get_object_or_404, redirect, render

from applications.commandes.panier import Panier
from applications.noyau.contexte import pays_courant
from applications.tarifs.selecteurs import TarifManquant

from .calculs import calculer_prix_gateau
from .forms import CompositionGateauForm, DemandeDecorationForm, DemandeSurpriseForm
from .models import DemandeDecoration
from .services import creer_demande_decoration


def _calculer(request, form):
    """Renvoie (devis, erreur) pour un formulaire valide, dans la zone du pays de livraison."""
    pays = pays_courant(request)
    if pays is None:
        return None, "Aucun pays de livraison n'est disponible."
    try:
        devis = calculer_prix_gateau(
            pays.zone_tarifaire, form.cleaned_data["nb_parts"], form.cleaned_data["nb_etages"],
            form.options_choisies(),
        )
        return devis, ""
    except TarifManquant:
        return None, f"Le prix n'est pas encore défini pour une livraison en {pays.nom}."


def composer_gateau(request):
    form = CompositionGateauForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        devis, erreur = _calculer(request, form)
        if erreur:
            form.add_error(None, erreur)
        else:
            d = form.cleaned_data
            details = {"nom_sur_gateau": d["nom_sur_gateau"], "precisions": d["precisions"]}
            if d.get("modele"):
                extension = os.path.splitext(d["modele"].name)[1].lower()
                details["modele"] = default_storage.save(f"modeles/{uuid4().hex}{extension}", d["modele"])
            Panier(request.session).ajouter_gateau(
                d["nb_parts"], d["nb_etages"], [o.pk for o in form.options_choisies()], details
            )
            return redirect("commandes:panier")
    return render(request, "personnalisation/composer_gateau.html", {"form": form})


def prix_gateau(request):
    """Fragment de page appelé pendant que le client choisit : renvoie le devis à jour."""
    form = CompositionGateauForm(request.GET)
    devis, erreur = (None, "")
    if form.is_valid():
        devis, erreur = _calculer(request, form)
    else:
        erreur = "Complétez vos choix pour voir le prix."
    return render(request, "personnalisation/_devis.html", {"devis": devis, "erreur": erreur})


def demande_decoration(request):
    pays = pays_courant(request)
    if pays is None:
        return redirect("noyau:accueil")
    form = DemandeDecorationForm(request.POST or None, request.FILES or None, pays=pays)
    if request.method == "POST" and form.is_valid():
        demande = creer_demande_decoration(
            form=form, pays=pays, client=request.user if request.user.is_authenticated else None
        )
        request.session["derniere_demande_decoration"] = demande.numero
        return redirect("personnalisation:decoration_confirmation", numero=demande.numero)
    return render(request, "personnalisation/demande_decoration.html", {"form": form})


def demande_surprise(request):
    """Une surprise sur mesure : même parcours que la décoration (demande puis devis), avec ses propres questions."""
    pays = pays_courant(request)
    if pays is None:
        return redirect("noyau:accueil")
    form = DemandeSurpriseForm(request.POST or None, request.FILES or None, pays=pays)
    if request.method == "POST" and form.is_valid():
        demande = creer_demande_decoration(
            form=form, pays=pays, client=request.user if request.user.is_authenticated else None,
            genre=DemandeDecoration.Genre.SURPRISE,
        )
        request.session["derniere_demande_decoration"] = demande.numero
        return redirect("personnalisation:decoration_confirmation", numero=demande.numero)
    return render(request, "personnalisation/demande_decoration.html", {
        "form": form, "surprise": True,
        "titre_page": "Une surprise sur mesure",
        "intro": "Racontez-nous l'occasion et la personne à surprendre : notre équipe imagine la surprise avec vous et vous répond avec un devis.",
    })


def confirmation_decoration(request, numero):
    if request.session.get("derniere_demande_decoration") != numero:
        return redirect("noyau:accueil")
    demande = get_object_or_404(DemandeDecoration, numero=numero)
    return render(request, "personnalisation/confirmation_decoration.html", {"demande": demande})