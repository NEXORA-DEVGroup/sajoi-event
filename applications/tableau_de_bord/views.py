from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from applications.abonnements import cips
from applications.abonnements.models import Abonnement, DroitAvantage, Echeance, ReglagesAbonnements
from applications.abonnements.services import creer_droits, marquer_payee, utiliser_droit
from applications.catalogue.models import Produit
from applications.commandes.models import Commande
from applications.notifications.services import envoyer_email_journalise
from applications.personnalisation.models import DemandeDecoration

from .forms import PaiementEcheanceForm, SuiviDecorationForm
from .permissions import (
    droit_requis, equipe_requise, peut_gerer_abonnements, peut_gerer_decorations, peut_passer_a,
)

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
    contexte = {
        "comptes": [(Commande.Statut(code).label, n) for code, n in comptes.items()],
        "stock_faible": Produit.objects.filter(
            actif=True, suivre_stock=True, quantite_en_stock__lte=SEUIL_STOCK_FAIBLE
        ),
        "dernieres": _avec_actions(request.user, dernieres),
        "nouvelles_demandes": None,
        "abonnements_a_activer": None,
        "abonnements_suspendus": None,
    }
    if peut_gerer_decorations(request.user):
        contexte["nouvelles_demandes"] = DemandeDecoration.objects.filter(
            statut=DemandeDecoration.Statut.NOUVELLE
        ).count()
    if peut_gerer_abonnements(request.user):
        contexte["abonnements_a_activer"] = Abonnement.objects.filter(statut=Abonnement.Statut.EN_ATTENTE).count()
        contexte["abonnements_suspendus"] = Abonnement.objects.filter(statut=Abonnement.Statut.SUSPENDU).count()
    return render(request, "tableau_de_bord/accueil.html", contexte)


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


# --- Abonnements (propriétaire) ---

@droit_requis(peut_gerer_abonnements)
def abonnements(request):
    statut = request.GET.get("statut", "")
    liste = Abonnement.objects.select_related("client", "formule")
    if statut in Abonnement.Statut.values:
        liste = liste.filter(statut=statut)
    page = Paginator(liste, 20).get_page(request.GET.get("page"))
    lignes = [
        {"abonnement": a, "prochaine": a.echeances.exclude(statut=Echeance.Statut.PAYEE).order_by("rang").first()}
        for a in page
    ]
    return render(request, "tableau_de_bord/abonnements.html", {
        "lignes": lignes, "page": page, "statut": statut, "statuts": Abonnement.Statut.choices,
    })


@droit_requis(peut_gerer_abonnements)
def abonnement_detail(request, numero):
    abonnement = get_object_or_404(Abonnement.objects.select_related("client", "formule"), numero=numero)
    if abonnement.statut == Abonnement.Statut.ACTIF:
        creer_droits(abonnement)  # au cas où un avantage a été chiffré après l'activation
    contexte = {
        "abonnement": abonnement,
        "echeances": abonnement.echeances.all(),
        "formulaire": PaiementEcheanceForm(),
        "droits": abonnement.droits.select_related("avantage"),
        "cips": None,
    }
    if abonnement.type == Abonnement.Type.PARTENAIRE and ReglagesAbonnements.charger().programme_partenaire_actif:
        contexte["cips"] = {
            "points": cips.points(abonnement), "parts": cips.parts_acquises(abonnement),
            "prochain": cips.prochain_palier(abonnement), "paliers": cips.liste_paliers(abonnement), "ecritures": abonnement.ecritures_cips.order_by("-id")[:20],
        }
    return render(request, "tableau_de_bord/abonnement_detail.html", contexte)


@droit_requis(peut_gerer_abonnements)
@require_POST
def utiliser_avantage(request, numero, droit_id):
    droit = get_object_or_404(DroitAvantage, pk=droit_id, abonnement__numero=numero)
    try:
        utiliser_droit(droit, par=request.user, note=request.POST.get("note", "")[:200])
    except ValueError as erreur:
        messages.error(request, str(erreur))
    else:
        messages.success(request, f"« {droit.avantage.libelle} » : utilisation enregistrée.")
    return redirect("gestion:abonnement", numero=numero)


@droit_requis(peut_gerer_abonnements)
@require_POST
def payer_echeance(request, numero, rang):
    echeance = get_object_or_404(Echeance, abonnement__numero=numero, rang=rang)
    form = PaiementEcheanceForm(request.POST)
    if echeance.statut == Echeance.Statut.PAYEE:
        messages.error(request, "Cette échéance est déjà payée.")
    elif form.is_valid():
        marquer_payee(echeance, mode=form.cleaned_data["mode"], reference=form.cleaned_data["reference"])
        messages.success(request, f"Échéance {rang} enregistrée comme payée.")
    else:
        messages.error(request, "Choisissez le mode de paiement.")
    return redirect("gestion:abonnement", numero=numero)


# --- Demandes de décoration (propriétaire et pâtissier) ---

@droit_requis(peut_gerer_decorations)
def decorations(request):
    statut = request.GET.get("statut", "")
    liste = DemandeDecoration.objects.select_related("ville")
    if statut in DemandeDecoration.Statut.values:
        liste = liste.filter(statut=statut)
    page = Paginator(liste, 20).get_page(request.GET.get("page"))
    return render(request, "tableau_de_bord/decorations.html", {
        "page": page, "statut": statut, "statuts": DemandeDecoration.Statut.choices,
    })


@droit_requis(peut_gerer_decorations)
def decoration_detail(request, numero):
    demande = get_object_or_404(DemandeDecoration.objects.select_related("ville", "pays"), numero=numero)
    form = SuiviDecorationForm(request.POST or None, instance=demande)
    if request.method == "POST" and form.is_valid():
        suivi = form.save(commit=False)
        if form.cleaned_data["prevenir_client"]:
            suivi.statut = DemandeDecoration.Statut.DEVIS_ENVOYE
        suivi.save()
        if form.cleaned_data["prevenir_client"]:
            prenom = (suivi.nom_client.split() or [""])[0]
            envoyer_email_journalise(
                suivi.email, f"Votre devis de décoration {suivi.numero}",
                f"Bonjour {prenom},\n\nVoici le devis pour votre décoration du {suivi.date_evenement:%d/%m/%Y} : "
                f"{suivi.devis_montant:.0f} {suivi.devise}.\nRépondez à ce message ou contactez-nous pour le valider.\n\n"
                "L'équipe SAJOI Event",
                "devis_decoration",
            )
            messages.success(request, "Devis envoyé au client.")
        else:
            messages.success(request, "Modifications enregistrées.")
        return redirect("gestion:decoration", numero=numero)
    return render(request, "tableau_de_bord/decoration_detail.html", {
        "demande": demande, "form": form, "photos": demande.photos.all(),
    })