# Routes de paiements
from django.urls import path

from . import views

app_name = "paiements"

urlpatterns = [
    path("recu/commande/<str:numero>/", views.recu_commande, name="recu_commande"),
    path("commande/<str:numero>/", views.statut_paiement, name="statut"),
    path("commande/<str:numero>/reessayer/", views.reessayer_paiement, name="reessayer"),
    path("test/<int:pk>/", views.passerelle_test, name="passerelle_test"),
    path("notification/<slug:prestataire>/", views.notification, name="notification"),
]
