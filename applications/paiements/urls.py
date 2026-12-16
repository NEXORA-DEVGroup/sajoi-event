# Routes de paiements
from django.urls import path

from . import views

app_name = "paiements"

urlpatterns = [
    path("recu/commande/<str:numero>/", views.recu_commande, name="recu_commande"),
]
