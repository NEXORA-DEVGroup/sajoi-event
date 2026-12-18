# Vues de paiements
from django.conf import settings
from django.contrib import messages
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from applications.commandes.models import Commande

from .fournisseurs import PRESTATAIRES
from .fournisseurs.base import PrestataireNonConfigure
from .models import Paiement
from .recus import numero_recu_commande, paiement_pour_recu, recu_commande_pdf
from .services import confirmer_paiement, echouer_paiement, initier_paiement, moyens_disponibles


def peut_voir_commande(request, commande):
    """Le personnel, le client connecté, ou la personne qui vient de passer ou de suivre la commande."""
    user = request.user
    if user.is_authenticated and (user.is_staff or commande.client_id == user.id):
        return True
    return commande.numero in (request.session.get("recus_autorises") or []) or \
        request.session.get("derniere_commande") == commande.numero


def recu_commande(request, numero):
    commande = get_object_or_404(Commande, numero=numero)
    paiement = paiement_pour_recu(commande)
    # Même réponse « introuvable » dans les deux cas, pour ne rien révéler à un inconnu.
    if paiement is None or not peut_voir_commande(request, commande):
        return HttpResponse("Reçu introuvable.", status=404, content_type="text/plain; charset=utf-8")
    reponse = HttpResponse(recu_commande_pdf(paiement), content_type="application/pdf")
    reponse["Content-Disposition"] = f'attachment; filename="{numero_recu_commande(paiement)}.pdf"'
    return reponse


def _commande_visible(request, numero):
    commande = get_object_or_404(Commande, numero=numero)
    if not peut_voir_commande(request, commande):
        raise Http404
    return commande


def statut_paiement(request, numero):
    """Page « Payer ma commande » : où en est le paiement, et le moyen de réessayer."""
    commande = _commande_visible(request, numero)
    paiement = commande.paiements.first()
    modes = [m for m in moyens_disponibles(commande.zone_tarifaire) if m.code != "livraison"]
    return render(request, "paiements/statut.html", {
        "commande": commande,
        "paiement": paiement,
        "reussi": commande.paiements.filter(statut=Paiement.Statut.REUSSI).exists(),
        "modes": modes,
        "recu_disponible": paiement_pour_recu(commande) is not None,
    })


@require_POST
def reessayer_paiement(request, numero):
    commande = _commande_visible(request, numero)
    if commande.paiements.filter(statut=Paiement.Statut.REUSSI).exists() or commande.statut == Commande.Statut.ANNULEE:
        return redirect("paiements:statut", numero=numero)
    try:
        _, resultat = initier_paiement(commande, request.POST.get("mode_paiement") or None)
    except (ValueError, PrestataireNonConfigure) as erreur:
        messages.error(request, str(erreur) or "Impossible de démarrer le paiement.")
        return redirect("paiements:statut", numero=numero)
    return redirect(resultat.url_redirection or reverse("paiements:statut", args=[numero]))


def passerelle_test(request, pk):
    """Fausse page de paiement du prestataire de test (développement seulement)."""
    if not settings.DEBUG:
        raise Http404
    paiement = get_object_or_404(Paiement, pk=pk)
    commande = _commande_visible(request, paiement.commande.numero)
    if request.method == "POST":
        if request.POST.get("resultat") == "reussi":
            confirmer_paiement(paiement, reference=paiement.reference_externe)
        else:
            echouer_paiement(paiement)
        return redirect("paiements:statut", numero=commande.numero)
    return render(request, "paiements/passerelle_test.html", {"paiement": paiement, "commande": commande})


@csrf_exempt
@require_POST
def notification(request, prestataire):
    """Adresse appelée par le prestataire pour annoncer qu'un paiement est réussi ou a échoué."""
    classe = PRESTATAIRES.get(prestataire)
    if classe is None:
        raise Http404
    try:
        annonce = classe().lire_notification(request)
    except ValueError:
        return HttpResponse("Notification refusée.", status=400, content_type="text/plain; charset=utf-8")
    paiement = Paiement.objects.filter(reference_externe=annonce.reference).first()
    if paiement is None:
        raise Http404
    if annonce.reussi:
        confirmer_paiement(paiement)
    else:
        echouer_paiement(paiement)
    return HttpResponse("ok", content_type="text/plain; charset=utf-8")
