# Routes de abonnements
from django.urls import path

from . import views

app_name = "abonnements"

urlpatterns = [
    path("", views.formules, name="formules"),
    path("souscrire/<slug:code>/", views.souscrire_vue, name="souscrire"),
    path("mes-abonnements/", views.mes_abonnements, name="mes_abonnements"),
    path("<str:numero>/", views.detail, name="detail"),
]