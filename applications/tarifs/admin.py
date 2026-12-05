# Enregistrement des modèles de tarifs dans l'admin Django
from django.contrib import admin

from .models import ArticleTarifaire, Tarif


class TarifInline(admin.TabularInline):
    model = Tarif
    extra = 1
    ordering = ("zone", "-date_effet")


@admin.register(ArticleTarifaire)
class ArticleTarifaireAdmin(admin.ModelAdmin):
    list_display = ("nom", "code", "categorie")
    list_filter = ("categorie",)
    search_fields = ("nom", "code")
    inlines = [TarifInline]


@admin.register(Tarif)
class TarifAdmin(admin.ModelAdmin):
    list_display = ("article", "zone", "montant", "date_effet")
    list_filter = ("zone", "article__categorie")
    search_fields = ("article__nom",)