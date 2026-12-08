# Routes de tableau_de_bord
from django.urls import path

from . import views

app_name = "gestion"

urlpatterns = [
    path("", views.accueil, name="accueil"),
    path("commandes/", views.commandes, name="commandes"),
    path("commandes/<str:numero>/statut/", views.changer_statut, name="statut"),
]