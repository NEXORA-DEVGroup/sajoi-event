# Vues de noyau
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from applications.catalogue.selecteurs import prix_produit, produits_disponibles

from .contexte import zone_courante
from .models import Pays


def accueil(request):
    zone = zone_courante(request)
    cartes = [(p, prix_produit(p, zone) if zone else None) for p in produits_disponibles()[:8]]
    return render(request, "accueil.html", {"cartes": cartes})


@require_POST
def choisir_pays(request):
    code = request.POST.get("pays")
    if Pays.objects.filter(code_iso=code, actif=True).exists():
        request.session["pays_code"] = code
    suite = request.POST.get("next", "/")
    if not url_has_allowed_host_and_scheme(suite, allowed_hosts={request.get_host()}):
        suite = "/"
    return redirect(suite)