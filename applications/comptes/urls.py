# Routes de comptes
from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

app_name = "comptes"

urlpatterns = [
    path("inscription/", views.inscription, name="inscription"),
    path("connexion/", views.Connexion.as_view(), name="connexion"),
    path("deconnexion/", LogoutView.as_view(), name="deconnexion"),
    path("confirmer/<str:token>/", views.confirmer, name="confirmer"),
    path("renvoyer/", views.renvoyer_confirmation, name="renvoyer"),
    path("profil/", views.profil, name="profil"),
    path("commandes/", views.mes_commandes, name="commandes"),
    path("commandes/<str:numero>/", views.detail_commande, name="detail_commande"),
]