# Routes de noyau
from django.urls import path

from . import views

app_name = "noyau"

urlpatterns = [
    path("", views.accueil, name="accueil"),
    path("pays/", views.choisir_pays, name="choisir_pays"),
    path("contact/", views.contact, name="contact"),
    path("mentions-legales/", views.mentions_legales, name="mentions_legales"),
    path("conditions-de-vente/", views.conditions_de_vente, name="conditions_de_vente"),
    path("confidentialite/", views.confidentialite, name="confidentialite"),
    path("robots.txt", views.robots, name="robots"),
    path("sitemap.xml", views.sitemap, name="sitemap"),
]
