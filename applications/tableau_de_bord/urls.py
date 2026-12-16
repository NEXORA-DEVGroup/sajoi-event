from django.urls import path

from . import views

app_name = "gestion"

urlpatterns = [
    path("", views.accueil, name="accueil"),
    path("commandes/", views.commandes, name="commandes"),
    path("commandes/<str:numero>/statut/", views.changer_statut, name="statut"),
    path("abonnements/", views.abonnements, name="abonnements"),
    path("abonnements/<str:numero>/", views.abonnement_detail, name="abonnement"),
    path("abonnements/<str:numero>/echeances/<int:rang>/payer/", views.payer_echeance, name="payer_echeance"),
    path("abonnements/<str:numero>/avantages/<int:droit_id>/utiliser/", views.utiliser_avantage, name="utiliser_avantage"),
    path("decorations/", views.decorations, name="decorations"),
    path("decorations/<str:numero>/", views.decoration_detail, name="decoration"),
]