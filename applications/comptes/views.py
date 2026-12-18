# Vues de comptes
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from applications.commandes.models import Commande
from applications.commandes.reception import chemin as chemin_reception, peut_repondre
from applications.commandes.suivi import date_livraison, etapes_suivi

from .forms import ConnexionForm, InscriptionForm, ProfilForm
from .services import confirmer_email, envoyer_confirmation


class Connexion(LoginView):
    template_name = "comptes/connexion.html"
    authentication_form = ConnexionForm
    redirect_authenticated_user = True


def inscription(request):
    if request.user.is_authenticated:
        return redirect("comptes:profil")
    form = InscriptionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        envoyer_confirmation(request, user)
        return redirect("comptes:profil")
    return render(request, "comptes/inscription.html", {"form": form})


def confirmer(request, token):
    user = confirmer_email(token)
    return render(request, "comptes/confirmation_email.html", {"reussi": user is not None})


@login_required
@require_POST
def renvoyer_confirmation(request):
    if not request.user.email_verifie:
        envoyer_confirmation(request, request.user)
    return redirect("comptes:profil")


@login_required
def profil(request):
    form = ProfilForm(request.POST or None, instance=request.user)
    enregistre = False
    if request.method == "POST" and form.is_valid():
        form.save()
        enregistre = True
    return render(request, "comptes/profil.html", {"form": form, "enregistre": enregistre})


@login_required
def mes_commandes(request):
    commandes = Commande.objects.filter(client=request.user)
    return render(request, "comptes/mes_commandes.html", {"commandes": commandes})


@login_required
def detail_commande(request, numero):
    commande = get_object_or_404(Commande, numero=numero, client=request.user)
    return render(request, "comptes/detail_commande.html", {
        "commande": commande, "etapes": etapes_suivi(commande), "date_livraison": date_livraison(commande),
        "lien_reception": chemin_reception(commande) if peut_repondre(commande) else "",
    })