# Vues de tableau_de_bord
from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from applications.catalogue.models import Produit
from applications.commandes.models import Commande
from applications.personnalisation.models import DemandeDecoration

from .permissions import equipe_requise, peut_passer_a

SEUIL_STOCK_FAIBLE = 3

LIBELLES_ACTION = {
    "en_preparation": "Passer en préparation",
    "en_livraison": "Passer en livraison",
    "livree": "Marquer comme livrée",
}


def _action_suivante(user, commande):
    """L'étape suivante que cet utilisateur peut déclencher pour cette commande, ou None."""
    if commande.statut not in Commande.ETAPES or commande.statut == Commande.Statut.LIVREE:
        return None
    suivante = Commande.ETAPES[Commande.ETAPES.index(commande.statut) + 1]
    if not peut_passer_a(user, suivante):
        return None
    return {"code": suivante, "libelle": LIBELLES_ACTION[suivante]}


def _peut_annuler(user, commande):
    return commande.statut not in (Commande.Statut.LIVREE, Commande.Statut.ANNULEE) and peut_passer_a(user, "annulee")


def _avec_actions(user, commandes):
    return [
        {"commande": c, "suivante": _action_suivante(user, c), "annulable": _peut_annuler(user, c)}
        for c in commandes
    ]


@equipe_requise
def accueil(request):
    comptes = {code: Commande.objects.filter(statut=code).count() for code in Commande.ETAPES}
    dernieres = Commande.objects.select_related("ville_livraison")[:8]
    return render(request, "tableau_de_bord/accueil.html", {
        "comptes": [(Commande.Statut(code).label, n) for code, n in comptes.items()],
        "nouvelles_demandes": DemandeDecoration.objects.filter(statut=DemandeDecoration.Statut.NOUVELLE).count(),
        "stock_faible": Produit.objects.filter(
            actif=True, suivre_stock=True, quantite_en_stock__lte=SEUIL_STOCK_FAIBLE
        ),
        "dernieres": _avec_actions(request.user, dernieres),
    })


@equipe_requise
def commandes(request):
    statut = request.GET.get("statut", "")
    liste = Commande.objects.select_related("ville_livraison")
    if statut in Commande.Statut.values:
        liste = liste.filter(statut=statut)
    page = Paginator(liste, 20).get_page(request.GET.get("page"))
    return render(request, "tableau_de_bord/commandes.html", {
        "lignes": _avec_actions(request.user, page),
        "page": page,
        "statut": statut,
        "statuts": Commande.Statut.choices,
    })


@equipe_requise
@require_POST
def changer_statut(request, numero):
    commande = get_object_or_404(Commande, numero=numero)
    nouveau = request.POST.get("statut", "")
    if not peut_passer_a(request.user, nouveau):
        messages.error(request, "Votre rôle ne permet pas cette action.")
    else:
        try:
            commande.changer_statut(nouveau, par=request.user)
            messages.success(request, f"{commande.numero} : {commande.get_statut_display().lower()}.")
        except ValueError as erreur:
            messages.error(request, str(erreur))
    return redirect(request.POST.get("retour") or "gestion:commandes")