# Vues de abonnements
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from applications.noyau.contexte import pays_courant

from .forms import SouscriptionForm
from .models import Abonnement, FormuleAbonnement, ReglagesAbonnements
from .services import prix_abonnement, souscrire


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
    return render(request, "abonnements/formules.html", {"cartes": cartes})


@login_required
def souscrire_vue(request, code):
    formule = get_object_or_404(FormuleAbonnement, code=code, active=True)
    reglages = ReglagesAbonnements.charger()
    form = SouscriptionForm(
        request.POST or None, programme_partenaire_actif=reglages.programme_partenaire_actif,
        initial={"pays_service": pays_courant(request)},
    )
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            abonnement = souscrire(
                client=request.user, formule=formule, type_abonne=d["type_abonne"], rythme=d["rythme"],
                pays_service=d["pays_service"], nom_beneficiaire=d["nom_beneficiaire"],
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
    return render(request, "abonnements/detail.html", {
        "abonnement": abonnement,
        "echeances": abonnement.echeances.all(),
        "avantages": abonnement.formule.avantages.all(),
    })