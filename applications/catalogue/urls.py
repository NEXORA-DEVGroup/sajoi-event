# Routes de catalogue
from django.urls import path

from . import views

app_name = "catalogue"

urlpatterns = [
    path("produit/<slug:slug>/", views.fiche_produit, name="produit"),
    path("<slug:slug>/", views.liste_categorie, name="categorie"),
]