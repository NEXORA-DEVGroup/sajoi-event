import re

from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from applications.catalogue.models import Produit
from applications.noyau.contexte import pays_courant
from applications.paiements.fournisseurs.base import PrestataireNonConfigure
from applications.paiements.recus import paiement_pour_recu
from applications.paiements.services import initier_paiement, moyens_actifs
from applications.tarifs.selecteurs import TarifManquant

from .forms import CommandeForm, SuiviForm
from .models import Commande
from .panier import Panier
from .services import creer_commande


def _zone(request):
    pays = pays_courant(request)
    return pays, (pays.zone_tarifaire if pays else None)


def voir_panier(request):
    pays, zone = _zone(request)
    lignes, total = Panier(request.session).detailler(zone) if zone else ([], 0)
    bloque = any(l["erreur"] for l in lignes)
    return render(request, "commandes/panier.html", {"lignes": lignes, "total": total, "bloque": bloque})


@require_POST
def ajouter(request, produit_id):
    produit = get_object_or_404(Produit, pk=produit_id, actif=True, categorie__active=True)
    try:
        quantite = int(request.POST.get("quantite", 1))
    except ValueError:
        quantite = 1
    Panier(request.session).ajouter_produit(produit.pk, quantite)
    return redirect("commandes:panier")


@require_POST
def retirer(request, index):
    Panier(request.session).retirer(index)
    return redirect("commandes:panier")


def valider(request):
    pays, zone = _zone(request)
    panier = Panier(request.session)
    lignes, total = panier.detailler(zone) if zone else ([], 0)
    if not lignes or any(l["erreur"] for l in lignes):
        return redirect("commandes:panier")

    moyens = list(moyens_actifs())
    initial = {}
    if request.user.is_authenticated:
        initial = {
            "nom_client": request.user.get_full_name(),
            "telephone": request.user.telephone,
            "email": request.user.email,
        }
    form = CommandeForm(request.POST or None, pays=pays, moyens=moyens, initial=initial)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            with transaction.atomic():
                commande = creer_commande(
                    client=request.user if request.user.is_authenticated else None,
                    nom_client=d["nom_client"], telephone=d["telephone"], email=d["email"],
                    pays_livraison=pays, ville_livraison=d["ville"], secteur_livraison=d.get("secteur"),
                    adresse_livraison=d["adresse_livraison"], mode_paiement=d["mode_paiement"],
                    lignes=Panier.lignes_pour_commande(lignes),
                    date_evenement=d["date_evenement"], note=d["note"],
                )
                initier_paiement(commande)
        except (ValueError, TarifManquant, PrestataireNonConfigure) as erreur:
            form.add_error(None, str(erreur) or "Impossible de valider la commande.")
        else:
            panier.vider()
            request.session["derniere_commande"] = commande.numero
            return redirect("commandes:confirmation", numero=commande.numero)

    return render(request, "commandes/validation.html", {
        "form": form, "lignes": lignes, "total": total, "sans_paiement": not moyens,
    })


def confirmation(request, numero):
    if request.session.get("derniere_commande") != numero:
        return redirect("commandes:suivi")
    commande = get_object_or_404(Commande, numero=numero)
    return render(request, "commandes/confirmation.html", {
        "commande": commande, "recu_disponible": paiement_pour_recu(commande) is not None,
    })


def _chiffres(texte):
    return re.sub(r"\D", "", texte or "")


def _contact_correspond(commande, contact):
    contact = contact.strip()
    if "@" in contact:
        return bool(commande.email) and commande.email.lower() == contact.lower()
    a, b = _chiffres(contact), _chiffres(commande.telephone)
    return len(a) >= 6 and len(b) >= 6 and (a.endswith(b) or b.endswith(a))


def suivi(request):
    form = SuiviForm(request.POST or None)
    commande, introuvable = None, False
    if request.method == "POST" and form.is_valid():
        numero = form.cleaned_data["numero"].strip().upper()
        contact = form.cleaned_data["contact"]
        commande = Commande.objects.filter(numero=numero).first()
        if commande is None or not _contact_correspond(commande, contact):
            commande, introuvable = None, True
        else:
            # Contact vérifié : cette personne peut télécharger le reçu de cette commande.
            autorises = request.session.get("recus_autorises") or []
            if commande.numero not in autorises:
                request.session["recus_autorises"] = autorises[-19:] + [commande.numero]

    etapes = []
    if commande and commande.statut != Commande.Statut.ANNULEE:
        position = Commande.ETAPES.index(commande.statut)
        for i, code in enumerate(Commande.ETAPES):
            etat = "fait" if i < position else ("en_cours" if i == position else "a_venir")
            etapes.append({"nom": Commande.Statut(code).label, "etat": etat,
                           "texte": {"fait": "Terminé", "en_cours": "Étape actuelle", "a_venir": "À venir"}[etat]})
    return render(request, "commandes/suivi.html", {
        "form": form, "commande": commande, "introuvable": introuvable, "etapes": etapes,
        "recu_disponible": bool(commande) and paiement_pour_recu(commande) is not None,
    })