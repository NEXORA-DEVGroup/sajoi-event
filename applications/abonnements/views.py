# Vues de abonnements
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from applications.noyau.contexte import pays_courant

from . import cips
from .forms import SouscriptionForm
from applications.paiements.recus import eligible_echeance, numero_recu_echeance, recu_echeance_pdf

from .tirage import tirage_gagne
from .models import Abonnement, FormuleAbonnement, PalierCips, ReglagesAbonnements
from .services import creer_droits, prix_abonnement, souscrire


def formules(request):
    """La page « Choisissez votre formule », avec les prix de la zone du pays choisi."""
    pays = pays_courant(request)
    zone = pays.zone_tarifaire if pays else None
    partenaire_ouvert = ReglagesAbonnements.charger().programme_partenaire_actif
    cartes = []
    for formule in FormuleAbonnement.objects.filter(active=True).prefetch_related("avantages"):
        cartes.append({
            "formule": formule,
            "annuel": prix_abonnement(formule, Abonnement.Type.SIMPLE, Abonnement.Rythme.ANNUEL, zone) if zone else None,
            "mensuel": prix_abonnement(formule, Abonnement.Type.SIMPLE, Abonnement.Rythme.MENSUEL, zone) if zone else None,
            "partenaire": (
                prix_abonnement(formule, Abonnement.Type.PARTENAIRE, Abonnement.Rythme.MENSUEL, zone)
                if zone and partenaire_ouvert else None
            ),
        })
    reglages = ReglagesAbonnements.charger()
    return render(request, "abonnements/formules.html", {
        "cartes": cartes,
        "partenaire_ouvert": partenaire_ouvert,
        "partenaire_disponible": any(c["partenaire"] for c in cartes),
        "reglages": reglages,
        "paliers": PalierCips.objects.order_by("seuil"),
    })


@login_required
def souscrire_vue(request, code):
    formule = get_object_or_404(FormuleAbonnement, code=code, active=True)
    reglages = ReglagesAbonnements.charger()
    form = SouscriptionForm(
        request.POST or None, programme_partenaire_actif=reglages.programme_partenaire_actif, formule=formule,
        initial={
            "pays_service": pays_courant(request),
            # Le bloc « Devenir client partenaire » renvoie ici avec ?type=partenaire.
            "type_abonne": Abonnement.Type.PARTENAIRE if request.GET.get("type") == "partenaire" else Abonnement.Type.SIMPLE,
        },
    )
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            abonnement = souscrire(
                client=request.user, formule=formule, type_abonne=d["type_abonne"], rythme=d["rythme"],
                pays_service=d["pays_service"], nom_beneficiaire=d["nom_beneficiaire"],
                personne_supplementaire=d.get("personne_supplementaire", ""),
            )
        except ValueError as erreur:
            form.add_error(None, str(erreur))
        else:
            return redirect("abonnements:detail", numero=abonnement.numero)
    return render(request, "abonnements/souscrire.html", {"formule": formule, "form": form})


@login_required
def mes_abonnements(request):
    return render(request, "abonnements/mes_abonnements.html", {
        "abonnements": Abonnement.objects.filter(client=request.user).select_related("formule"),
    })


@login_required
def detail(request, numero):
    abonnement = get_object_or_404(Abonnement, numero=numero, client=request.user)
    if abonnement.statut == Abonnement.Statut.ACTIF:
        creer_droits(abonnement)
    droits = {d.avantage_id: d for d in abonnement.droits.all()}
    avantages = [(a, droits.get(a.pk)) for a in abonnement.formule.avantages.all()]
    contexte = {"abonnement": abonnement, "echeances": [(e, eligible_echeance(e)) for e in abonnement.echeances.all()], "avantages": avantages, "cips": None, "tirage": tirage_gagne(abonnement)}
    if abonnement.type == Abonnement.Type.PARTENAIRE and ReglagesAbonnements.charger().programme_partenaire_actif:
        contexte["cips"] = {
            "points": cips.points(abonnement), "parts": cips.parts_acquises(abonnement),
            "prochain": cips.prochain_palier(abonnement), "paliers": cips.liste_paliers(abonnement),
        }
    return render(request, "abonnements/detail.html", contexte)

@login_required
def recu_echeance(request, numero, rang):
    """Reçu PDF d'une échéance payée en ligne, réservé au client de l'abonnement."""
    abonnement = get_object_or_404(Abonnement, numero=numero, client=request.user)
    echeance = get_object_or_404(abonnement.echeances, rang=rang)
    if not eligible_echeance(echeance):
        return HttpResponse("Reçu introuvable.", status=404, content_type="text/plain; charset=utf-8")
    reponse = HttpResponse(recu_echeance_pdf(echeance), content_type="application/pdf")
    reponse["Content-Disposition"] = f'attachment; filename="{numero_recu_echeance(echeance)}.pdf"'
    return reponse
