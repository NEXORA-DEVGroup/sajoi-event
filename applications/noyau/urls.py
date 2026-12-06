# Routes de noyau
from django.urls import path

from . import views

app_name = "noyau"

urlpatterns = [
    path("", views.accueil, name="accueil"),
    path("pays/", views.choisir_pays, name="choisir_pays"),
]