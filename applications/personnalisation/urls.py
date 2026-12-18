# Routes de personnalisation
from django.urls import path

from . import views

app_name = "personnalisation"

urlpatterns = [
    path("gateau/", views.composer_gateau, name="gateau"),
    path("gateau/prix/", views.prix_gateau, name="prix"),
    path("decoration/", views.demande_decoration, name="decoration"),
    path("surprise/", views.demande_surprise, name="surprise"),
    path("decoration/confirmation/<str:numero>/", views.confirmation_decoration, name="decoration_confirmation"),
]