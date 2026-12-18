# Routes de commandes
from django.urls import path

from . import views

app_name = "commandes"

urlpatterns = [
    path("panier/", views.voir_panier, name="panier"),
    path("panier/ajouter/<int:produit_id>/", views.ajouter, name="ajouter"),
    path("panier/retirer/<int:index>/", views.retirer, name="retirer"),
    path("commande/", views.valider, name="valider"),
    path("commande/confirmation/<str:numero>/", views.confirmation, name="confirmation"),
    path("suivi/", views.suivi, name="suivi"),
    path("commande/reception/<str:jeton>/", views.reception, name="reception"),
]