# Enregistrement des modèles de tarifs dans l'admin Django
from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline

from .models import ArticleTarifaire, Tarif


class TarifInline(TabularInline):
    model = Tarif
    extra = 1
    ordering = ("zone", "-date_effet")


@admin.register(ArticleTarifaire)
class ArticleTarifaireAdmin(ModelAdmin):
    list_display = ("nom", "code", "categorie")
    list_filter = ("categorie",)
    search_fields = ("nom", "code")
    inlines = [TarifInline]


@admin.register(Tarif)
class TarifAdmin(ModelAdmin):
    list_display = ("article", "zone", "montant", "date_effet")
    list_filter = ("zone", "article__categorie")
    search_fields = ("article__nom",)