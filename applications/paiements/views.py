# Vues de paiements
from django.http import HttpResponse
from django.shortcuts import get_object_or_404

from applications.commandes.models import Commande

from .recus import numero_recu_commande, paiement_pour_recu, recu_commande_pdf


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
